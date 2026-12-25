"""A manager app with phone access wired to fakes: FakeAcme for Let's Encrypt and the public DNS, a recording DNS
provider writing its TXT records into FakeAcme's DNS, a LAN address and a clock the test sets, and the HTTPS listener
on loopback ports picked at random. Invented names, tokens and addresses."""

from __future__ import annotations

import asyncio
import socket
import ssl
import time
from dataclasses import dataclass, field
from pathlib import Path

from conftest import OFFLINE_SOURCES, NoPing, OfflineIcons, OfflinePages, OfflinePush
from cryptography import x509
from FakeAcme import DIRECTORY_URL, FakeAcme
from fastapi.testclient import TestClient

from automaton_manager.phoneaccess.dns.DnsProvider import ProviderFailed
from automaton_manager.phoneaccess.PhoneAccessDeps import PhoneAccessDeps
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig

NAME = "invented-name.duckdns.org"
TOKEN = "invented-token"
LAN_IP = "192.0.2.40"
SETUP_TIMEOUT_SECONDS = 20


def FreePort() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


async def NoSleep(seconds: float) -> None:
    await asyncio.sleep(0)


@dataclass
class ProviderLog:
    acme: FakeAcme
    # method name -> the ProviderFailed it raises
    failures: dict[str, ProviderFailed] = field(default_factory=dict)
    calls: list[tuple] = field(default_factory=list)
    # what CheckAccount reports when the setup is sent no name (myaddr learns it from the key)
    keyName: str = ""
    tokens: list[str] = field(default_factory=list)


class FakeProvider:
    def __init__(self, record: ProviderLog, name: str, token: str) -> None:
        self._record = record
        self._name = name
        record.tokens.append(token)

    def _Call(self, method: str, *arguments: str) -> None:
        self._record.calls.append((method, *arguments))
        if method in self._record.failures:
            raise self._record.failures[method]

    async def CheckAccount(self) -> str:
        self._Call("CheckAccount")
        self._name = self._name or self._record.keyName
        return self._name

    async def SetAddress(self, ip: str) -> None:
        self._Call("SetAddress", ip)

    async def SetTxt(self, value: str, ip: str) -> None:
        self._Call("SetTxt", value, ip)
        self._record.acme.dns[f"_acme-challenge.{self._name}"] = [value]

    async def ClearTxt(self) -> None:
        self._Call("ClearTxt")
        self._record.acme.dns.pop(f"_acme-challenge.{self._name}", None)


class Rig:
    def __init__(self, dataDir: Path, ports: tuple[int, ...] | None = None) -> None:
        self.dataDir = dataDir
        self.acme = FakeAcme()
        self.provider = ProviderLog(self.acme)
        self.lanIp = LAN_IP
        self.tunnels: list[str] = []
        self.now = time.time()
        self.ports = ports or (FreePort(), FreePort())
        self.deps = PhoneAccessDeps(send=self.acme, sleep=NoSleep, lanIp=lambda: self.lanIp,
                                    isTunnel=lambda address: address in self.tunnels,
                                    buildProvider=lambda provider, name, token, send: FakeProvider(self.provider,
                                                                                                   name, token),
                                    directoryUrl=DIRECTORY_URL, clock=lambda: self.now, httpsHost="127.0.0.1",
                                    httpsPorts=self.ports)

    def App(self):
        return CreateApp(ServerConfig(agentToken="test-agent-token"), self.dataDir, webDir=self.dataDir / "no-web",
                         calendarSources=OFFLINE_SOURCES, iconFetcher=OfflineIcons, pageFetcher=OfflinePages,
                         pushPost=OfflinePush, ping=NoPing, phoneAccessDeps=self.deps)

    def Client(self) -> TestClient:
        return TestClient(self.App())


def Service(client: TestClient):
    return client.app.state.context.phoneAccess


def StartDdns(client: TestClient, ip: str = "", provider: str = "duckdns") -> dict:
    response = client.post("/api/phone-access/ddns", json={"provider": provider, "name": NAME, "token": TOKEN,
                                                           "ip": ip})
    assert response.status_code == 202, response.text
    return WaitForSetup(client)


def WaitForSetup(client: TestClient) -> dict:
    deadline = time.monotonic() + SETUP_TIMEOUT_SECONDS
    while True:
        status = client.get("/api/phone-access").json()
        if not status["setup"]["running"]:
            return status
        assert time.monotonic() < deadline, "the setup job never finished"
        time.sleep(0.02)


def Steps(status: dict) -> list[tuple[str, str, str]]:
    return [(step["key"], step["state"], step["code"]) for step in status["setup"]["steps"]]


def ServedCert(port: int, caPem: bytes, name: str = NAME) -> x509.Certificate:
    """The certificate the HTTPS listener hands a client asking for name, checked against the fake CA."""
    context = ssl.create_default_context(cadata=caPem.decode())
    with (socket.create_connection(("127.0.0.1", port), timeout=5) as raw,
          context.wrap_socket(raw, server_hostname=name) as tls):
        return x509.load_der_x509_certificate(tls.getpeercert(binary_form=True))

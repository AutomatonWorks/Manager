"""A stand-in for the server's phone access service, for the desktop's wizard and panel: the same methods and Status
JSON as the contract, a setup that ends at once with the steps a test gives it, and every call recorded. Runs on an
asyncio loop of its own thread, like the desktop's backend."""

from __future__ import annotations

import asyncio
import copy
import threading
from types import SimpleNamespace

# invented values: never a real name or address
FAKE_NAME = "myname.duckdns.org"
FAKE_LAN_IP = "192.168.2.40"
FAKE_URL = f"https://{FAKE_NAME}/"


class BadAddress(Exception):
    """Named like the service's own: the local link maps it by name."""


class SetupRunning(Exception):
    pass


def Steps(**states: str) -> list[dict]:
    """The four setup steps, "done" unless given: Steps(account="failed:badToken")."""
    steps = []
    for key in ("account", "address", "certificate", "server"):
        state, _sep, code = states.get(key, "done").partition(":")
        steps.append({"key": key, "state": state, "code": code, "detail": ""})
    return steps


def OffStatus() -> dict:
    return {"mode": "off", "url": "", "provider": "", "name": "", "ip": "", "port": 0, "certExpires": "",
            "renewError": "", "setup": {"running": False, "name": "", "steps": []}}


class FakePhoneService:
    def __init__(self) -> None:
        self.status = OffStatus()
        self.steps = Steps()
        self.refuseAddress = ""
        # the name a key-only service (myaddr) reports for the key; "" until the account check passes
        self.keyName = ""
        self.saved: list[str] = []
        self.started: list[tuple[str, str, str, str]] = []
        self.turnedOff = 0
        self.nonces: list[str] = []
        self.seen: set[str] = set()

    def Status(self) -> dict:
        return copy.deepcopy(self.status)

    async def SaveAddress(self, url: str) -> None:
        if self.refuseAddress:
            raise BadAddress(self.refuseAddress)
        self.saved.append(url)
        self.status.update(mode="address", url=url)

    async def StartDdns(self, provider: str, name: str, token: str, ip: str) -> None:
        self.started.append((provider, name, token, ip))
        failed = any(step["state"] == "failed" for step in self.steps)
        learned = name or self.keyName
        self.status.update(mode="off" if failed else "ddns", url="" if failed else f"https://{learned}/",
                           provider=provider, name=learned, ip=ip or FAKE_LAN_IP, port=443,
                           certExpires="2027-03-14",
                           setup={"running": False, "name": learned, "steps": copy.deepcopy(self.steps)})

    async def TurnOff(self) -> None:
        self.turnedOff += 1
        self.status = OffStatus()

    async def NewNonce(self) -> str:
        self.nonces.append(f"nonce{len(self.nonces) + 1}")
        return self.nonces[-1]

    def NonceSeen(self, nonce: str) -> bool:
        return nonce in self.seen


class ServiceLoop:
    """An asyncio loop in a thread, with the service as its server context's phoneAccess."""

    def __init__(self, service: FakePhoneService) -> None:
        self.loop = asyncio.new_event_loop()
        self.context = SimpleNamespace(phoneAccess=service)
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()

    def Running(self) -> tuple[SimpleNamespace, asyncio.AbstractEventLoop]:
        return self.context, self.loop

    def Close(self) -> None:
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(5)
        self.loop.close()

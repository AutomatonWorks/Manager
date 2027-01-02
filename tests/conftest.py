"""Shared fixtures: a throwaway data folder, an app on it, and a real server on a free port for agent tests."""

from __future__ import annotations

import asyncio
import importlib.util
import os
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from automaton_manager.eventcalendar.sources.SourceFetch import CalendarSources
from automaton_manager.headerlinks.PageFetch import FetchedPage
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig

MAX_WORKERS = 8

# the phone access modules import Qt at the top; the Linux runner has no PySide6
if importlib.util.find_spec("PySide6") is None:
    collect_ignore = [  # pylint: disable=invalid-name
        "phoneaccess/test_PhoneAccessLinks.py",
        "phoneaccess/test_PhoneAccessPanel.py",
        "phoneaccess/test_PhoneAccessWizard.py",
    ]


def _Offline(game: str) -> object:
    raise OSError(f"tests never reach the network ({game})")


# the calendar's sources for every app a test builds: a fetch fails as if offline
OFFLINE_SOURCES = CalendarSources(fetchEnnead=_Offline, fetchAutomatonWorks=_Offline)


def OfflineIcons(url: str, limit: int) -> bytes | None:
    return None


def OfflinePages(url: str, limit: int) -> FetchedPage | None:
    return None


def OfflinePush(endpoint: str, body: bytes, headers: dict[str, str]) -> int:
    raise OSError("tests never reach the network (push)")


def NoPing(ip: str) -> bool:
    return False

# invented values: never a real hostname, token or id
FAKE_TOKEN = "test-agent-token"
FAKE_CLIENT_ID = "0123456789abcdef0123456789abcdef"
FAKE_CLIENT_NAME = "TEST-PC-01"
TEST_SCRYPT_N = 2**4
TEST_PASSWORD = "invented-test-password"
TEST_EMAIL = "tester@example.com"


def LogIn(testClient: TestClient) -> TestClient:
    """Logs in, setting the dashboard password first on a fresh data folder; every /api route needs a session."""
    route = "/api/auth/setup" if testClient.get("/api/auth").json()["setupRequired"] else "/api/auth/login"
    testClient.post(route, json={"email": TEST_EMAIL, "password": TEST_PASSWORD}).raise_for_status()
    return testClient


@pytest.fixture(autouse=True)
def CheapPasswordHash(monkeypatch) -> None:
    """The real scrypt cost is ~50 ms a hash and nearly every test logs in. Each hash keeps its own cost, so a
    cheap one still checks like a real one."""
    monkeypatch.setattr("automaton_manager.auth.UserStore.SCRYPT_N", TEST_SCRYPT_N)


@pytest.fixture
def dataDir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def serverConfig() -> ServerConfig:
    return ServerConfig(agentToken=FAKE_TOKEN)


@pytest.fixture
def client(serverConfig: ServerConfig, tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(CreateApp(serverConfig, tmp_path / "data", webDir=tmp_path / "no-web",
                              calendarSources=OFFLINE_SOURCES, iconFetcher=OfflineIcons,
                              pageFetcher=OfflinePages, pushPost=OfflinePush, ping=NoPing)) as testClient:
        yield LogIn(testClient)


def FreePort() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def WaitFor(condition, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "condition never became true"
        time.sleep(0.05)


class LiveServer:
    def __init__(self, config: ServerConfig, dataDir: Path, webDir: Path) -> None:
        self.port = FreePort()
        self.baseUrl = f"http://127.0.0.1:{self.port}"
        self.agentUrl = f"ws://127.0.0.1:{self.port}/ws/agent"
        self._server = uvicorn.Server(uvicorn.Config(CreateApp(config, dataDir, webDir=webDir,
                                                               calendarSources=OFFLINE_SOURCES, iconFetcher=OfflineIcons, pushPost=OfflinePush,
                                                               ping=NoPing), host="127.0.0.1",
                                                     port=self.port, log_level="warning"))
        self._thread = threading.Thread(target=lambda: asyncio.run(self._server.serve()), daemon=True)

    def Start(self) -> None:
        self._thread.start()
        deadline = time.monotonic() + 10
        while not self._server.started:
            if time.monotonic() > deadline:
                raise TimeoutError("test server did not start")
            time.sleep(0.02)
        self.http = httpx.Client(base_url=self.baseUrl)
        self.http.post("/api/auth/setup", json={"email": TEST_EMAIL, "password": TEST_PASSWORD}).raise_for_status()

    def Stop(self) -> None:
        self.http.close()
        self._server.should_exit = True
        self._thread.join(timeout=10)

    def Clients(self) -> list[dict]:
        return self.http.get("/api/clients").json()["clients"]


@pytest.fixture
def liveServer(serverConfig: ServerConfig, tmp_path: Path) -> Iterator[LiveServer]:
    server = LiveServer(serverConfig, tmp_path / "data", tmp_path / "no-web")
    server.Start()
    yield server
    server.Stop()


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items):
    """Keep real server lifecycles on one worker, including tests that request liveServer through wired."""
    for item in items:
        if "liveServer" in item.fixturenames:
            item.add_marker(pytest.mark.xdist_group("liveServer"))


def pytest_xdist_auto_num_workers(config):
    """Whole folders run on up to 8 processes; named files stay in one, where starting workers costs more than it saves."""
    runsFolder = any(Path(argument).is_dir() for argument in config.args)
    return min(os.cpu_count() or 1, MAX_WORKERS) if runsFolder else 0

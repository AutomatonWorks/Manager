import asyncio
import contextlib
import threading
import time

import httpx
import pytest
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN
from FakeAutomatons import FakePlatform, InstallFake

from automaton_manager.agent.Agent import Agent
from automaton_manager.agent.LocalAutomatons import LocalAutomatons
from automaton_manager.server import SettingsAudit


def _WaitFor(condition, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "condition never became true"
        time.sleep(0.05)


@pytest.fixture
def wired(liveServer, tmp_path):
    """A live server with one agent connected, whose PC has one closed fake automaton."""
    platform = FakePlatform()
    automatons = LocalAutomatons([{"exe": str(InstallFake(tmp_path / "fake"))}], platform)
    agent = Agent(liveServer.agentUrl, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME, automatons)
    loop = asyncio.new_event_loop()
    task = loop.create_task(agent.Run())
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()
    _WaitFor(lambda: liveServer.Clients() and liveServer.Clients()[0]["automatons"])
    yield liveServer, platform

    async def StopAgent():
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task

    asyncio.run_coroutine_threadsafe(StopAgent(), loop).result(5)
    loop.call_soon_threadsafe(loop.stop)
    thread.join(5)
    loop.close()


def _Command(server, body):
    return httpx.post(f"{server.baseUrl}/api/clients/{FAKE_CLIENT_ID}/command", json=body, timeout=10)


def test_TheClientListCarriesItsAutomatons(wired):
    server, _platform = wired
    [automaton] = server.Clients()[0]["automatons"]
    assert automaton["id"] == "Fake-Automaton"
    assert automaton["status"]["state"] == "closed"
    assert [mode["key"] for mode in automaton["manifest"]["launchModes"]] == ["open_game", "dailies"]


def test_ARunFromTheDashboardStartsTheClosedAutomaton(wired):
    server, platform = wired
    response = _Command(server, {"action": "run", "data": {"automaton": "Fake-Automaton", "mode": "dailies"}})
    assert response.status_code == 200
    assert response.json()["result"]["started"] is True
    [start] = [call for call in platform.calls if call[0] == "start"]
    assert start[2:4] == ("launch", "dailies")


def test_ARunWithAPickReachesTheAutomatonsCommandLine(wired):
    server, platform = wired
    pick = {"typeId": 3, "stageId": 12, "amount": 160, "espresso": 0}
    response = _Command(server, {"action": "run", "data": {"automaton": "Fake-Automaton", "macro": "farm",
                                                            "pick": pick}})
    assert response.json()["result"]["started"] is True
    [start] = [call for call in platform.calls if call[0] == "start"]
    assert (start[2], start[3], start[5]) == ("macro", "farm", pick)


@pytest.mark.parametrize("pick", [{}, [], "typeId=3", {"typeId": True}, {"typeId": 1.5}, {"typeId": 1_000_001},
                                  {"1a": 1}, {f"key{index}": 1 for index in range(9)}])
def test_ABadPickIsA422AndNothingStarts(wired, pick):
    server, platform = wired
    response = _Command(server, {"action": "run", "data": {"automaton": "Fake-Automaton", "macro": "farm",
                                                            "pick": pick}})
    assert response.status_code == 422
    assert not [call for call in platform.calls if call[0] == "start"]


def test_ALaunchModeTakesNoPick(wired):
    server, _platform = wired
    response = _Command(server, {"action": "run", "data": {"automaton": "Fake-Automaton", "mode": "dailies",
                                                            "pick": {"typeId": 3}}})
    assert response.status_code == 422


def test_ASettingsWriteIsAuditedOnTheManager(wired, tmp_path):
    server, _platform = wired
    request = {"op": "write", "account": "0", "values": {"fast": True}}
    response = _Command(server, {"action": "settings", "data": {"automaton": "Fake-Automaton", "request": request}})
    assert response.json() == {"ok": True, "result": {"ok": True, "applied": "now"}}
    [entry] = SettingsAudit.ReadAll(tmp_path / "data")
    assert (entry["client"], entry["automaton"], entry["values"], entry["applied"]) == \
        (FAKE_CLIENT_ID, "Fake-Automaton", {"fast": True}, "now")


def test_AnOfflineClientIsA409(liveServer):
    response = _Command(liveServer, {"action": "refresh"})
    assert response.status_code == 409


def test_AnUnknownActionIsA422(wired):
    server, _platform = wired
    assert _Command(server, {"action": "format"}).status_code == 422

import asyncio
import contextlib
import subprocess
import threading
import time

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN
from FakeAutomatons import FakePlatform, InstallFake

from automaton_manager.agent.Agent import Agent
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs import StepRunner
from automaton_manager.server import SettingsAudit


def _WaitFor(condition, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "condition never became true"
        time.sleep(0.05)


@pytest.fixture
def wired(liveServer, tmp_path, monkeypatch):
    """A live server with one agent connected, whose PC has one closed fake automaton."""
    # this automaton never answers its pipe, so a Stop has nothing to wait for
    monkeypatch.setattr(StepRunner, "STOP_START_SECONDS", 0)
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
    return server.http.post(f"/api/clients/{FAKE_CLIENT_ID}/command", json=body, timeout=10)


def test_TheClientListCarriesItsAutomatons(wired):
    server, _platform = wired
    [automaton] = server.Clients()[0]["automatons"]
    assert automaton["id"] == "Fake-Automaton"
    assert automaton["status"]["state"] == "closed"
    assert [mode["key"] for mode in automaton["manifest"]["launchModes"]] == ["open_game", "dailies"]


def _Starts(platform):
    return [call for call in platform.calls if call[0] == "start"]


def _RunOf(*steps: dict) -> dict:
    return {"action": "run", "data": {"steps": list(steps)}}


def _Run(server):
    return server.Clients()[0]["run"] or {}


def test_TargetCannotDisappearOnTheWayToAnOlderAutomaton(wired):
    server, platform = wired
    step = {"automaton": "Fake-Automaton", "mode": "dailies", "account": "4"}
    assert _Command(server, _RunOf(step)).json()["result"]["ok"]
    _WaitFor(lambda: _Run(server).get("outcome") == "halted")
    assert "verified account switching" in _Run(server)["reason"]
    assert not _Starts(platform)
    assert _Command(server, _RunOf({**step, "account": ""})).status_code == 422
    assert _Command(server, _RunOf({**step, "preset": {"account": "0", "values": {}}})).status_code == 422


def test_ARunFromTheDashboardStartsTheClosedAutomatonAndShowsAsRunning(wired):
    server, platform = wired
    response = _Command(server, _RunOf({"automaton": "Fake-Automaton", "mode": "dailies"}))
    assert response.json() == {"ok": True, "woke": False, "result": {"ok": True, "accepted": "run"}}
    _WaitFor(lambda: _Starts(platform))
    assert _Starts(platform)[0][2:4] == ("launch", "dailies")
    _WaitFor(lambda: _Run(server).get("state") == "running")
    assert (_Run(server)["automaton"], _Run(server)["step"], _Run(server)["total"]) == ("Fake-Automaton", 1, 1)
    assert server.Clients()[0]["runAge"] >= 0

    assert _Command(server, {"action": "stop"}).json()["result"] == {"ok": True, "accepted": "stop"}
    _WaitFor(lambda: _Run(server).get("state") == "idle")
    ended = _Run(server)
    assert ended.pop("endedAt") > 0
    assert ended == {"state": "idle", "outcome": "halted", "reason": "aborted", "haltedBy": "user"}
    assert server.Clients()[0]["runAge"] is None


def test_ARunWithAPickReachesTheAutomatonsCommandLine(wired):
    server, platform = wired
    pick = {"typeId": 3, "stageId": 12, "amount": 160, "espresso": 0}
    _Command(server, _RunOf({"automaton": "Fake-Automaton", "macro": "farm", "pick": pick}))
    _WaitFor(lambda: _Starts(platform))
    [start] = _Starts(platform)
    assert (start[2], start[3], start[5]) == ("macro", "farm", pick)
    _Command(server, {"action": "stop"})


def test_RunAnywayReachesTheAutomatonsCommandLine(wired):
    server, platform = wired
    _Command(server, _RunOf({"automaton": "Fake-Automaton", "macro": "claim", "ignoreLocks": True}))
    _WaitFor(lambda: _Starts(platform))
    [start] = _Starts(platform)
    assert (start[3], start[-1]) == ("claim", "ignoreLocks")
    _Command(server, {"action": "stop"})


def test_TheLocksOfAnAccountComeThroughTheSettingsAction(wired):
    server, platform = wired
    request = {"op": "locks", "account": "0"}
    response = _Command(server, {"action": "settings", "data": {"automaton": "Fake-Automaton", "request": request}})
    assert response.json()["result"] == {"ok": True, "applied": "now"}
    assert platform.calls[-1][2] == {"v": 1, "op": "locks", "account": "0"}


def test_ARunThatCannotStartSaysWhyInTheRunState(wired):
    server, platform = wired
    response = _Command(server, _RunOf({"automaton": "Fake-Automaton", "mode": "launch_menu", "onFinish": "none"}))
    assert response.json()["result"] == {"ok": True, "accepted": "run"}
    _WaitFor(lambda: _Run(server).get("outcome") == "halted")
    assert "no launch mode chosen" in _Run(server)["reason"]
    assert not _Starts(platform)


def test_ARunRunsWithTheTimeoutsOfSettings(wired):
    server, platform = wired
    timeouts = {"launchTimeout": 1, "stallTimeout": 0}
    assert server.http.put("/api/run_timeouts", json=timeouts).json() == timeouts
    _Command(server, _RunOf({"automaton": "Fake-Automaton", "mode": "dailies", "onFinish": "none"}))
    _WaitFor(lambda: _Run(server).get("outcome") == "failed")
    assert _Run(server)["reason"] == "Fake-Automaton: still running after the run time limit of 1s"
    assert _Starts(platform)


@pytest.mark.parametrize("data", [{"steps": [{"automaton": "Fake-Automaton", "mode": "dailies", "onFinish": "explode"}]},
                                  {"steps": [{"automaton": "Fake-Automaton"}]}, {"steps": "all"}, {"steps": []},
                                  {"automaton": "Fake-Automaton", "mode": "dailies"}])
def test_ABadRunIsA422(wired, data):
    server, platform = wired
    assert _Command(server, {"action": "run", "data": data}).status_code == 422
    assert not _Starts(platform)


def test_CloseGameAndStartAutomatonAnswerWithTheAgentsResult(wired):
    server, _platform = wired
    closed = _Command(server, {"action": "close_game", "data": {"automaton": "Fake-Automaton"}})
    assert closed.json()["result"] == {"ok": True, "closed": []}
    started = _Command(server, {"action": "start_automaton", "data": {"automaton": "Fake-Automaton"}})
    assert started.json()["result"] == {"ok": False, "error": "failed", "detail": "Fake-Automaton's game isn't open"}


@pytest.mark.parametrize("pick", [{}, [], "typeId=3", {"typeId": True}, {"typeId": 1.5}, {"typeId": 1_000_001},
                                  {"1a": 1}, {f"key{index}": 1 for index in range(9)}])
def test_ABadPickIsA422AndNothingStarts(wired, pick):
    server, platform = wired
    response = _Command(server, _RunOf({"automaton": "Fake-Automaton", "macro": "farm", "pick": pick}))
    assert response.status_code == 422
    assert not [call for call in platform.calls if call[0] == "start"]


def test_ALaunchModeTakesNoPick(wired):
    server, _platform = wired
    response = _Command(server, _RunOf({"automaton": "Fake-Automaton", "mode": "dailies", "pick": {"typeId": 3}}))
    assert response.status_code == 422


def test_ASettingsWriteIsAuditedOnTheManager(wired, tmp_path):
    server, _platform = wired
    request = {"op": "write", "account": "0", "values": {"fast": True}}
    response = _Command(server, {"action": "settings", "data": {"automaton": "Fake-Automaton", "request": request}})
    assert response.json() == {"ok": True, "woke": False, "result": {"ok": True, "applied": "now"}}
    [entry] = SettingsAudit.ReadAll(tmp_path / "data")
    assert (entry["client"], entry["automaton"], entry["values"], entry["applied"]) == \
        (FAKE_CLIENT_ID, "Fake-Automaton", {"fast": True}, "now")


def test_AnOfflineClientIsA409(liveServer):
    response = _Command(liveServer, {"action": "refresh"})
    assert response.status_code == 409


def test_AnUnknownActionIsA422(wired):
    server, _platform = wired
    assert _Command(server, {"action": "format"}).status_code == 422


def test_TheLogButtonGetsTheRunsLinesSoFar(wired):
    server, _platform = wired
    response = _Command(server, {"action": "get_log"})
    assert response.json()["result"] == {"ok": True, "running": False, "lines": []}


def test_ThePullHistoryExportRunsOnThePcAndIsPolledForItsUrl(wired, monkeypatch):
    server, _platform = wired
    url = "https://example.invalid/getGachaLog?authkey=abc"
    monkeypatch.setattr(subprocess, "run", lambda args, **_kwargs: subprocess.CompletedProcess(args, 0, url, ""))
    started = _Command(server, {"action": "export_gacha", "data": {"game": "hsr"}}).json()["result"]
    assert started == {"ok": True, "running": True, "game": "hsr"}
    _WaitFor(lambda: not _Command(server, {"action": "gacha_result"}).json()["result"]["running"])
    result = _Command(server, {"action": "gacha_result"}).json()["result"]
    assert (result["ok"], result["game"], result["url"]) == (True, "hsr", url)


def test_APullHistoryExportNeedsAGameTheAgentKnows(wired):
    server, _platform = wired
    assert _Command(server, {"action": "export_gacha", "data": {}}).status_code == 422
    refused = _Command(server, {"action": "export_gacha", "data": {"game": "Get-Process"}}).json()["result"]
    assert refused == {"ok": False, "error": "refused", "detail": "no pull history export for 'Get-Process'"}

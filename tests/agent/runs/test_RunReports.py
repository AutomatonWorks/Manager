"""The reports of a run from the automaton's pipe to the dashboard's route: only steps that reached their end screen,
kept when a later step fails or the run is stopped, never the last run's beside a new one, readable with the PC off."""

from __future__ import annotations

import asyncio
import time

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN, WaitFor
from FakeAutomatons import FakePlatform, FakeWindow, InstallFake, ManifestJson, ScriptedAutomaton, SetGameExe, WaitIdle

from automaton_manager.agent.Agent import Agent
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs.RunEngine import RunEngine
from automaton_manager.agent.runs.RunSteps import RunSettings, RunStep
from automaton_manager.server.clients.ClientRegistry import ClientRegistry

GAME = "FakeGame.exe"
GAME_PID = 900
ROUTE = f"/api/clients/{FAKE_CLIENT_ID}/run_report"


def _Report(task: str = "Coffee", status: str = "done") -> dict:
    return {"account": "Main", "header": None, "items": [{"status": status, "name": task, "detail": ""}], "error": None}


class Rig:
    def __init__(self, tmp_path, ops: tuple[str, ...] = ("report",)) -> None:
        manifest = ManifestJson()
        manifest["remote_api"]["ops"].extend(ops)
        exe = InstallFake(tmp_path / "fake", manifest)
        SetGameExe(exe, f"D:/Games/Fake/{GAME}")
        self.platform = FakePlatform()
        self.platform.processes[GAME_PID] = GAME
        self.platform.windows.append(FakeWindow(77, "Fake Game", GAME_PID))
        self.automatons = LocalAutomatons([{"exe": str(exe)}], self.platform)
        self.engine = RunEngine(lambda: self.automatons, pollInterval=0)
        # {run id: its reports}; a run that is not here only logged in
        self.reports: dict[str, list] = {}
        self.platform.pipeReplies["report"] = (
            lambda request: {"ok": True, "reports": self.reports.get(request["runId"], [])})

    def Start(self, *modes: str, runId: str = "abc", onFinish: str = "none") -> None:
        steps = [RunStep("Fake-Automaton", "launch", mode, onFinish) for mode in modes]
        self.engine.StartRemote(steps, runId, RunSettings())

    def Tasks(self) -> list[tuple[int, str]]:
        entries = self.engine.runReports.Current()["entries"]
        return [(entry["step"], entry["items"][0]["name"]) for entry in entries]


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


def test_AQueueReportsItsStepsInOrderAndLeavesOutTheLogin(rig):
    ScriptedAutomaton(rig.platform, ["completed"] * 3)
    rig.reports = {"abc-1": [_Report("Coffee")], "abc-2": [_Report("Mail", "failed")]}
    rig.Start("dailies", "dailies", "open_game")
    WaitIdle(rig.engine)
    current = rig.engine.runReports.Current()
    assert (current["runId"], current["total"]) == ("abc", 3)
    assert current["startedAt"] <= current["entries"][0]["finishedAt"] <= current["endedAt"]
    assert rig.Tasks() == [(1, "Coffee"), (2, "Mail")]
    assert (current["entries"][0]["automaton"], current["entries"][0]["mode"]) == ("Fake-Automaton", "Do dailies")


@pytest.mark.parametrize(("ending", "tasks"), [
    ("silent", [(1, "Coffee")]),
    ("halt:user", [(1, "Coffee"), (2, "Mail")]),
])
def test_AHaltedStepKeepsWhatItHadDoneAndOneThatVanishedHasNoReport(rig, ending, tasks):
    ScriptedAutomaton(rig.platform, ["completed", ending, "completed"])
    rig.reports = {"abc-1": [_Report("Coffee")], "abc-2": [_Report("Mail")]}
    rig.Start("dailies", "dailies", "open_game")
    WaitIdle(rig.engine)
    assert rig.Tasks() == tasks


def test_AStepThatEndedInAnErrorKeepsItsReport(rig):
    ScriptedAutomaton(rig.platform, ["error"])
    crashed = {**_Report(), "error": {"summary": "Lost", "text": "Lost\nTraceback"}}
    rig.reports = {"abc-1": [crashed]}
    rig.Start("dailies")
    assert WaitIdle(rig.engine)["outcome"] == "failed"
    assert rig.engine.runReports.Current()["entries"][0]["error"] == crashed["error"]


def test_MultipleReportsMakeOneRetryWithJustThisStepsLog(rig):
    ScriptedAutomaton(rig.platform, ["error"])
    rig.automatons.EnsureLoaded()
    path = rig.automatons.Lookup("Fake-Automaton").dataDir / "Fake-Automaton.log"
    path.write_bytes(b"earlier run\n")
    rig.platform.CaptureError = lambda _platform, _image: b"jpeg"

    def Reply(_request):
        with path.open("ab") as stream:
            stream.write(b"only this step\n")
        return {"ok": True, "reports": [{**_Report(), "error": {"summary": "Lost", "text": "Traceback"}}, _Report()]}

    rig.platform.pipeReplies["report"] = Reply
    rig.Start("dailies")
    WaitIdle(rig.engine)
    [step] = rig.engine.runReports.Current()["steps"]
    assert step["failed"] and (step["reason"] == "Lost")
    assert step["request"] == {"automaton": "Fake-Automaton", "mode": "dailies", "onFinish": "none"}
    files = rig.engine.attachments.pending
    assert files["abc", "step-1.log"] == b"only this step\n"
    assert b"Traceback" in files["abc", "step-1-errors.log"]
    assert files["abc", "step-1-error-1.jpg"] == b"jpeg"


def test_LoginLimitIsRecordedButCannotBeRetried(rig):
    ScriptedAutomaton(rig.platform, ["halt:login_limit"])
    rig.Start("dailies")
    WaitIdle(rig.engine)
    [step] = rig.engine.runReports.Current()["steps"]
    assert step["failed"] and (step["request"] is None)


def test_AStoppedQueueKeepsWhatHadFinishedAndWhatTheOpenStepHadDone(rig):
    automaton = ScriptedAutomaton(rig.platform, ["completed", "never"])
    rig.reports = {"abc-1": [_Report("Coffee")]}
    rig.Start("dailies", "dailies")
    WaitFor(lambda: len(automaton.runs) == 2)
    assert rig.Tasks() == [(1, "Coffee")]
    assert rig.engine.runReports.Current()["endedAt"] is None
    # there once the automaton is told to stop
    rig.reports["abc-2"] = [_Report("Mail")]
    rig.engine.Stop()
    assert WaitIdle(rig.engine)["reason"] == "aborted"
    assert rig.Tasks() == [(1, "Coffee"), (2, "Mail")]
    assert rig.engine.runReports.Current()["endedAt"] is not None


def test_AStopWaitsForTheMacroToEndBeforeItAsksForTheReport(rig):
    automaton = ScriptedAutomaton(rig.platform, ["never"])
    rig.platform.pipeReplies["stop"] = {"ok": True, "stopped": True, "busy": None}
    askedWhileRunning = []

    def Reply(_request):
        askedWhileRunning.append(automaton.stopped == "")
        return {"ok": True, "reports": [_Report()]}

    rig.platform.pipeReplies["report"] = Reply
    rig.Start("dailies")
    WaitFor(lambda: len(automaton.runs) == 1)
    rig.engine.Stop()
    time.sleep(0.5)
    assert rig.engine.IsRunning()
    automaton.stopped = "abc-1"
    WaitIdle(rig.engine)
    assert askedWhileRunning == [False]
    assert rig.Tasks() == [(1, "Coffee")]


def test_ANewRunStartsWithoutTheLastOnesReports(rig):
    automaton = ScriptedAutomaton(rig.platform, ["completed", "never"])
    rig.reports = {"abc-1": [_Report("Coffee")]}
    rig.Start("dailies")
    WaitIdle(rig.engine)
    rig.Start("dailies", runId="next")
    WaitFor(lambda: len(automaton.runs) == 2)
    assert rig.engine.runReports.Current()["runId"] == "next"
    assert rig.Tasks() == []
    rig.engine.Stop()
    WaitIdle(rig.engine)


def test_TheReportIsReadBeforeTheGameCloses(rig):
    ScriptedAutomaton(rig.platform, ["completed"])
    openWhenAsked = []

    def Reply(_request):
        openWhenAsked.append(GAME_PID in rig.platform.processes)
        return {"ok": True, "reports": [_Report()]}

    rig.platform.pipeReplies["report"] = Reply
    rig.Start("dailies", onFinish="close")
    assert WaitIdle(rig.engine)["outcome"] == "completed"
    assert openWhenAsked == [True]
    assert GAME_PID not in rig.platform.processes


def _Unreachable(_request):
    raise OSError("pipe gone")


@pytest.mark.parametrize("reply", [{"ok": False, "error": "wrong_run"}, _Unreachable])
def test_AReportThatCannotBeReadNeverFailsItsStep(rig, reply):
    ScriptedAutomaton(rig.platform, ["completed"])
    rig.platform.pipeReplies["report"] = reply
    rig.Start("dailies")
    assert WaitIdle(rig.engine)["outcome"] == "completed"
    assert rig.Tasks() == []


def test_AnOlderAutomatonIsNotAskedAndTheLogSaysWhy(tmp_path, caplog):
    caplog.set_level("INFO")
    rig = Rig(tmp_path, ops=())
    ScriptedAutomaton(rig.platform, ["completed"])
    rig.Start("dailies")
    assert WaitIdle(rig.engine)["outcome"] == "completed"
    assert not [call for call in rig.platform.calls if (call[0] == "pipe") and (call[2]["op"] == "report")]
    assert any("too old to send its report" in line["msg"] for line in rig.engine.runLog.Lines())


@pytest.mark.parametrize(("ops", "modes", "hidden"), [
    (("report", "hideReport"), ("dailies", "dailies"), ["abc-1", "abc-2"]),
    (("report", "hideReport"), ("dailies",), []),
    (("report",), ("dailies", "dailies"), []),
], ids=["queue", "singleRun", "olderAutomaton"])
def test_OnlyAQueueKeepsTheReportWindowsShut(tmp_path, ops, modes, hidden):
    rig = Rig(tmp_path, ops=ops)
    automaton = ScriptedAutomaton(rig.platform, ["completed"] * len(modes))
    rig.Start(*modes)
    assert WaitIdle(rig.engine)["outcome"] == "completed"
    assert automaton.hidden == hidden


def test_TheDashboardReadsItLiveAndAfterThePcIsGone(liveServer, rig):
    automaton = ScriptedAutomaton(rig.platform, ["completed", "never"])
    rig.reports = {"abc-1": [_Report("Coffee")]}
    agent = Agent(liveServer.agentUrl, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME, rig.automatons, engine=rig.engine)

    def Read() -> dict:
        return liveServer.http.get(ROUTE).json()

    def Watch() -> None:
        assert Read() == {"report": None, "active": False, "supported": True}
        rig.Start("dailies", "dailies")
        WaitFor(lambda: len(automaton.runs) == 2)
        WaitFor(lambda: Read()["active"] and Read()["report"]["entries"])
        rig.engine.Stop()
        WaitIdle(rig.engine)
        WaitFor(lambda: Read()["report"]["endedAt"] is not None)

    async def Scenario() -> None:
        task = asyncio.create_task(agent.Run())
        await asyncio.wait_for(agent.connected.wait(), 5)
        await asyncio.to_thread(Watch)
        task.cancel()

    asyncio.run(Scenario())
    WaitFor(lambda: not liveServer.Clients()[0]["online"])
    after = Read()
    assert (after["active"], [entry["step"] for entry in after["report"]["entries"]]) == (False, [1])


def test_TheReportNeedsALogin(liveServer):
    liveServer.http.cookies.clear()
    assert liveServer.http.get(ROUTE).status_code == 401


def test_ForgettingAPcDropsItsReportAndAnOldAppSaysItSendsNone():
    registry = ClientRegistry()
    record = registry.Connect(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "1.0.0")
    assert registry.RunReport(FAKE_CLIENT_ID) == {"report": None, "active": False, "supported": False}
    record.reportsRuns = True
    registry.SetRunReport(FAKE_CLIENT_ID, {"runId": "abc", "endedAt": time.time(), "entries": []})
    registry.Disconnect(record)
    assert registry.RunReport(FAKE_CLIENT_ID)["report"]["runId"] == "abc"
    registry.Forget(FAKE_CLIENT_ID)
    assert registry.RunReport(FAKE_CLIENT_ID)["report"] is None

"""The run engine through its public interface, against the fake automaton and an invented PC (FakePlatform): every
run is a queue that goes step by step, a failed step has its automaton closed (its game only when the step closes it)
and the queue goes on, the finish actions with sleep only at the end of the queue and never close for a mode that ends
in the
game, one run at a time, Stop, the stall watchdog and timeout the run is started with, and the preset written before
its step."""

from __future__ import annotations

import threading
import time

import pytest
from FakeAutomatons import FakePlatform, FakeWindow, InstallFake, ManifestJson, ScriptedAutomaton, SetGameExe

from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs import StepRunner as StepRunnerModule
from automaton_manager.agent.runs.RunEngine import RunEngine
from automaton_manager.agent.runs.RunSteps import RunSettings, RunStep

GAME = "FakeGame.exe"
GAME_PID = 900
GAME_HWND = 77


def _WaitIdle(engine: RunEngine, seconds: float = 5.0) -> dict:
    deadline = time.monotonic() + seconds
    while engine.IsRunning():
        assert time.monotonic() < deadline, "the run never ended"
        time.sleep(0.02)
    return engine.State()


@pytest.fixture
def rig(tmp_path):
    exe = InstallFake(tmp_path / "fake")
    SetGameExe(exe, f"D:/Games/Fake/{GAME}")
    platform = FakePlatform()
    platform.processes[GAME_PID] = GAME
    platform.windows.append(FakeWindow(GAME_HWND, "Fake Game", GAME_PID))
    automatons = LocalAutomatons([{"exe": str(exe)}], platform)
    return RunEngine(lambda: automatons, pollInterval=0), platform


def _Step(mode: str = "dailies", onFinish: str = "none", **extra) -> RunStep:
    return RunStep("Fake-Automaton", "launch", mode, onFinish, **extra)


def _Start(engine: RunEngine, steps: list[RunStep], **settings) -> dict:
    return engine.StartRemote(steps, "abc", RunSettings(**settings))


def test_AnOlderAutomatonRefusesTheWholeTargetedQueueBeforeStarting(rig):
    engine, platform = rig
    _Start(engine, [_Step(), _Step(account="0")])
    assert engine.State()["outcome"] == "halted"
    assert "verified account switching" in engine.State()["reason"]
    assert not [call for call in platform.calls if call[0] in ("pipe", "start")]


def _InstallAccounts(tmp_path, platform) -> RunEngine:
    """The fake automaton with verified switching between the slots 0 and 4."""
    exe = InstallFake(tmp_path / "slots", {**ManifestJson(), "account_modes": ["dailies"]})
    SetGameExe(exe, f"D:/Games/Fake/{GAME}")
    platform.pipeReplies["accounts"] = {"ok": True, "accounts": [{"id": slot, "canLogin": True} for slot in ("0", "4")]}
    return RunEngine(lambda: LocalAutomatons([{"exe": str(exe)}], platform), pollInterval=0)


def test_AGameWithSeveralAccountsNeverRunsOnWhoeverIsLoggedIn(tmp_path):
    platform = FakePlatform()
    automaton = ScriptedAutomaton(platform, ["completed", "completed"])
    engine = _InstallAccounts(tmp_path, platform)
    _Start(engine, [_Step(account="4"), _Step()])
    assert engine.State()["outcome"] == "halted"
    assert "choose an account for" in engine.State()["reason"]
    assert automaton.runs == []


def test_AGameWithOneAccountOrAModeWithoutALoginNeedsNoneNamed(tmp_path):
    platform = FakePlatform()
    ScriptedAutomaton(platform, ["completed", "completed"])
    engine = _InstallAccounts(tmp_path, platform)
    _Start(engine, [_Step("open_game")])
    assert _WaitIdle(engine)["outcome"] == "completed"
    platform.pipeReplies["accounts"] = {"ok": True, "accounts": [{"id": "0", "canLogin": False}]}
    _Start(engine, [_Step()])
    assert _WaitIdle(engine)["outcome"] == "completed"


def test_TwoLaunchesOfOneGameKeepTheirOwnAccounts(tmp_path):
    platform = FakePlatform()
    ScriptedAutomaton(platform, ["completed", "completed"])
    engine = _InstallAccounts(tmp_path, platform)
    _Start(engine, [_Step(account="0"), _Step(account="7")])
    assert engine.State()["outcome"] == "halted"
    assert not [call for call in platform.calls if (call[0] == "pipe") and (call[2]["op"] == "launch")]
    _Start(engine, [_Step(account="4"), _Step(account="0")])
    assert _WaitIdle(engine)["outcome"] == "completed"
    launches = [call[2] for call in platform.calls if (call[0] == "pipe") and (call[2]["op"] == "launch")]
    assert [request["account"] for request in launches] == ["4", "0"]


def test_AQueueRunsEveryStepAndNeverTouchesThePcsPower(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["completed", "completed"])
    assert _Start(engine, [_Step(onFinish="minimize"), _Step("open_game")]) == {"ok": True, "accepted": "run"}
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "completed", "reason": ""}
    assert len(automaton.runs) == 2
    assert ("minimize", GAME_HWND) in platform.calls
    assert not [call for call in platform.calls if call[0] == "power"]


def test_AFailedStepSetToMinimizeKeepsItsGameAndTheQueueGoesOn(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["error", "completed"])
    _Start(engine, [_Step(onFinish="minimize"), _Step()])
    state = _WaitIdle(engine)
    assert state == {"state": "idle", "outcome": "failed",
                     "reason": "Fake-Automaton: the automaton reported an error (status=error)"}
    assert automaton.runs == ["abc-1", "abc-2"]
    assert GAME_PID in platform.processes
    assert ("close", GAME_HWND) not in platform.calls
    assert ("minimize", GAME_HWND) not in platform.calls


def test_AFailedStepSetToCloseHasItsGameClosed(rig):
    engine, platform = rig
    ScriptedAutomaton(platform, ["error", "completed"])
    _Start(engine, [_Step(onFinish="close"), _Step()])
    assert _WaitIdle(engine)["outcome"] == "failed"
    assert GAME_PID not in platform.processes


def test_AClosedGamesAutomatonIsGoneBeforeTheNextStep(rig, monkeypatch):
    engine, platform = rig
    monkeypatch.setattr(StepRunnerModule, "AUTOMATON_EXIT_SECONDS", 0)
    platform.processes[950] = "Fake-Automaton.exe"
    openAtLaunch = []
    automaton = ScriptedAutomaton(platform, ["completed", "completed"])

    def _Launch(request):
        openAtLaunch.append(950 in platform.processes)
        return automaton._Take(request)

    platform.pipeReplies["launch"] = _Launch
    _Start(engine, [_Step(onFinish="close"), _Step()])
    assert _WaitIdle(engine)["outcome"] == "completed"
    assert openAtLaunch == [True, False]


def test_SleepIsOnlyTheQueuesEndAction(rig):
    engine, platform = rig
    ScriptedAutomaton(platform, ["completed", "completed"])
    _Start(engine, [_Step(onFinish="sleep"), _Step()])
    assert _WaitIdle(engine)["outcome"] == "completed"
    assert not [call for call in platform.calls if call[0] == "power"]


def test_AFailedLastStepStillSleepsThePc(rig):
    engine, platform = rig
    ScriptedAutomaton(platform, ["completed", "error"])
    _Start(engine, [_Step(), _Step(onFinish="sleep")])
    assert _WaitIdle(engine)["outcome"] == "failed"
    assert ("close", GAME_HWND) in platform.calls
    assert ("power", "sleep") in platform.calls


def test_ASingleRunIsAQueueOfOne(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["silent"])
    assert _Start(engine, [_Step(onFinish="sleep")]) == {"ok": True, "accepted": "run"}
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "failed",
                                 "reason": "Fake-Automaton: the automaton exited without signalling EndScreen"}
    assert automaton.runs == ["abc-1"]
    assert ("power", "sleep") in platform.calls


def test_TheConfiguredFinishWinsOverTheOneTheAutomatonAskedFor(rig, caplog):
    engine, platform = rig
    caplog.set_level("INFO")
    ScriptedAutomaton(platform, ["completed"], asked="close")
    _Start(engine, [_Step(onFinish="none")])
    assert _WaitIdle(engine)["outcome"] == "completed"
    assert GAME_PID in platform.processes
    assert "the automaton asked for close in its status file - ignored" in caplog.text


def test_ClosingAGameThatSurvivesTheKillFailsTheStep(rig):
    engine, platform = rig
    platform.unkillable.add(GAME_PID)
    ScriptedAutomaton(platform, ["completed"])
    _Start(engine, [_Step(onFinish="close")])
    state = _WaitIdle(engine)
    assert state["outcome"] == "failed"
    assert "still running after a hard kill" in state["reason"]


def test_AFinishActionWithoutAGameWindowFailsTheStep(rig):
    engine, platform = rig
    platform.windows.clear()
    ScriptedAutomaton(platform, ["completed"])
    _Start(engine, [_Step(onFinish="minimize")])
    assert _WaitIdle(engine)["reason"] == f"Fake-Automaton: reached EndScreen but found no window of {GAME} to minimize"


def test_PreflightProblemsStopTheRunBeforeAnythingStarts(rig):
    engine, platform = rig
    _Start(engine, [_Step("launch_menu"), _Step(onFinish="explode")])
    assert engine.State() == {"state": "idle", "outcome": "halted", "reason": (
        "Fake-Automaton: no launch mode chosen - pick a launch mode for this entry; "
        "Fake-Automaton: invalid on_finish 'explode' (expected none, minimize, close or sleep)")}
    _Start(engine, [RunStep("Other-Automaton", "launch", "dailies")])
    assert engine.State() == {"state": "idle", "outcome": "halted", "reason": "no known automatons in the run"}
    assert not [call for call in platform.calls if call[0] in ("pipe", "start")]


def test_AMacroRunsOnItsOwnNeverInAQueue(rig):
    engine, platform = rig
    _Start(engine, [RunStep("Fake-Automaton", "macro", "farm"), _Step()])
    assert engine.State() == {"state": "idle", "outcome": "halted", "reason": "a macro runs on its own, never in a queue"}
    assert not [call for call in platform.calls if call[0] in ("pipe", "start")]


def test_StopHaltsAtTheCurrentStepAndNeverKillsTheAutomaton(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["never", "completed"])
    _Start(engine, [_Step(), _Step()])
    deadline = time.monotonic() + 5
    while not automaton.runs:
        assert time.monotonic() < deadline
        time.sleep(0.02)
    assert engine.State()["state"] == "running"
    engine.Stop()
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "halted", "reason": "aborted", "haltedBy": "user"}
    assert automaton.runs == ["abc-1"]
    assert automaton.stops == ["abc-1"]
    assert not [call for call in platform.calls if call[0] in ("close", "power")]


def test_TwoRunsThatEndAlikeAreReportedApart(rig):
    engine, _platform = rig
    assert "endedAt" not in engine.Report()
    _Start(engine, [RunStep("Nobody", "launch", "dailies")])
    first = engine.Report()
    time.sleep(0.05)
    _Start(engine, [RunStep("Nobody", "launch", "dailies")])
    second = engine.Report()
    assert first["reason"] == second["reason"]
    assert second["endedAt"] > first["endedAt"]


def test_AStopAsksAgainUntilTheFightIsOver(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["never"])
    automaton.fights = ["Combat", "Combat"]
    _Start(engine, [_Step()])
    engine.Stop()
    assert _WaitIdle(engine)["reason"] == "aborted"
    assert automaton.stops in ([], ["abc-1"] * 3)


@pytest.mark.parametrize(("haltedBy", "why"), [("user", "panic button"), ("login_limit", "too many requests")])
def test_AnAutomatonCanHaltTheWholeQueueAndStaysOpen(rig, haltedBy, why):
    engine, platform = rig
    platform.processes[950] = "Fake-Automaton.exe"
    automaton = ScriptedAutomaton(platform, [f"halt:{haltedBy}", "completed"])
    _Start(engine, [_Step(), _Step(onFinish="sleep")])
    state = _WaitIdle(engine)
    assert (state["outcome"], state["haltedBy"]) == ("halted", haltedBy)
    assert why in state["reason"]
    assert automaton.runs == ["abc-1"]
    assert 950 in platform.processes
    assert not [call for call in platform.calls if call[0] in ("close", "power")]


def test_AQuietLogClosesTheAutomatonButNotAGameSetToDoNothing(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["never", "completed"])
    _Start(engine, [_Step(), _Step()], stallTimeout=1)
    state = _WaitIdle(engine)
    assert state == {"state": "idle", "outcome": "failed", "reason": "Fake-Automaton: no log activity for 1s"}
    assert automaton.runs == ["abc-1", "abc-2"]
    assert GAME_PID in platform.processes
    assert ("close", GAME_HWND) not in platform.calls


def test_ARunPastItsTimeLimitKeepsAGameSetToDoNothingAndTheLastStepStillSleeps(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["never", "completed"])
    _Start(engine, [_Step(), _Step(onFinish="sleep")], launchTimeout=1, stallTimeout=0)
    state = _WaitIdle(engine)
    assert state["outcome"] == "failed"
    assert state["reason"] == "Fake-Automaton: still running after the run time limit of 1s"
    assert automaton.runs == ["abc-1", "abc-2"]
    assert GAME_PID in platform.processes
    assert ("power", "sleep") in platform.calls


def test_ASingleRunPastItsTimeLimitSleepsWhenItsEndActionIsSleep(rig):
    engine, platform = rig
    ScriptedAutomaton(platform, ["never"])
    _Start(engine, [_Step(onFinish="sleep")], launchTimeout=1, stallTimeout=0)
    assert _WaitIdle(engine)["reason"] == "Fake-Automaton: still running after the run time limit of 1s"
    assert ("power", "sleep") in platform.calls


def test_ARunTimeLimitOfZeroNeverEndsARun(rig):
    engine, platform = rig
    ScriptedAutomaton(platform, ["never"])
    _Start(engine, [_Step()], launchTimeout=0, stallTimeout=0)
    time.sleep(0.5)
    assert engine.IsRunning()
    engine.Stop()
    assert _WaitIdle(engine)["reason"] == "aborted"


def test_AClosedAutomatonIsStartedAndFollowedUntilItExits(rig):
    engine, platform = rig
    _Start(engine, [_Step()])
    deadline = time.monotonic() + 5
    while not [call for call in platform.calls if call[0] == "start"]:
        assert time.monotonic() < deadline
        time.sleep(0.02)
    [pid] = [pid for pid, name in platform.processes.items() if name == "Fake-Automaton.exe"]
    del platform.processes[pid]
    assert _WaitIdle(engine)["reason"] == "Fake-Automaton: the automaton exited without signalling EndScreen"


def test_AnAutomatonStillStartingIsToldItsGameGoesOnOnceItRuns(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["completed"] * 2)
    platform.running = False
    sendRequest = platform.SendRequest
    asked = []

    # closed for the first polls, then open with the run it was started for
    def SendRequest(pipeName, request, timeoutMs=5000):
        started = any(call[0] == "start" for call in platform.calls)
        if started and (not platform.running) and (request["op"] == "status"):
            asked.append(request)
            if len(asked) == 3:
                platform.running = True
                automaton.asksLogin = False
                automaton.runs.append("abc-1")
        return sendRequest(pipeName, request, timeoutMs)

    platform.SendRequest = SendRequest
    engine.StartRemote([_Step(), _Step()], "abc", RunSettings())
    assert _WaitIdle(engine)["outcome"] == "completed"
    assert automaton.runs == ["abc-1", "abc-2"]
    assert automaton.followed == ["abc-1"]


def test_AQueuedPresetIsWrittenRightBeforeItsStep(rig):
    engine, platform = rig
    ScriptedAutomaton(platform, ["completed"])
    preset = {"account": "0", "values": {"PresetStage": {"type": 2, "stage": 1}}}
    _Start(engine, [_Step(preset=preset)])
    _WaitIdle(engine)
    ops = [call[2]["op"] for call in platform.calls if call[0] == "pipe"]
    assert ops.index("write") < ops.index("launch")
    [write] = [call[2] for call in platform.calls if (call[0] == "pipe") and (call[2]["op"] == "write")]
    assert (write["account"], write["values"], write["source"]) == ("0", preset["values"], "queue")


def test_APresetThatCannotBeWrittenFailsItsStepBeforeItRuns(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["completed", "completed"])
    platform.pipeReplies["write"] = {"ok": False, "error": "refused", "detail": "unknown account"}
    preset = {"account": "9", "values": {"PresetStage": {"type": 2, "stage": 1}}}
    _Start(engine, [_Step(preset=preset), _Step()])
    state = _WaitIdle(engine)
    assert state["outcome"] == "failed"
    assert state["reason"] == "Fake-Automaton: could not write the preset stage (refused: unknown account)"
    assert automaton.runs == ["abc-2"]


def _InstallStageMode(tmp_path, platform) -> RunEngine:
    """The fake automaton with a launch mode that farms a stage."""
    manifest = ManifestJson()
    manifest["launch_modes"].append({"key": "battery", "label": "Use battery", "needs_stage": True,
                                     "ends_in_game": False})
    exe = InstallFake(tmp_path / "staged", manifest)
    SetGameExe(exe, f"D:/Games/Fake/{GAME}")
    return RunEngine(lambda: LocalAutomatons([{"exe": str(exe)}], platform), pollInterval=0)


def test_AModeThatNeedsAStageIsRefusedWithoutItsPreset(rig, tmp_path):
    _engine, platform = rig
    engine = _InstallStageMode(tmp_path, platform)
    _Start(engine, [_Step("battery")])
    assert engine.State() == {"state": "idle", "outcome": "halted",
                              "reason": "Fake-Automaton: Use battery needs a stage - pick one for this entry"}
    assert not [call for call in platform.calls if call[0] in ("pipe", "start")]


def test_AModeThatNeedsAStageRunsWithItsPreset(rig, tmp_path):
    _engine, platform = rig
    engine = _InstallStageMode(tmp_path, platform)
    automaton = ScriptedAutomaton(platform, ["completed"])
    _Start(engine, [_Step("battery", preset={"account": "0", "values": {"PresetStage": {"type": 2, "stage": 1}}})])
    assert _WaitIdle(engine)["outcome"] == "completed"
    assert automaton.runs == ["abc-1"]


def test_AnEmptyModeIsRefused(rig):
    engine, platform = rig
    _Start(engine, [_Step("")])
    assert engine.State()["reason"] == "Fake-Automaton: no launch mode chosen - pick a launch mode for this entry"
    assert not [call for call in platform.calls if call[0] in ("pipe", "start")]


def test_AModeThatEndsInTheGameNeverClosesItButStillMinimizes(rig):
    engine, platform = rig
    ScriptedAutomaton(platform, ["completed", "completed"])
    _Start(engine, [_Step("open_game", onFinish="minimize"), _Step("open_game", onFinish="close")])
    assert _WaitIdle(engine)["outcome"] == "completed"
    assert GAME_PID in platform.processes
    assert ("minimize", GAME_HWND) in platform.calls
    assert ("close", GAME_HWND) not in platform.calls


def test_AModeThatEndsInTheGameCanSleepWithTheGameOpen(rig):
    engine, platform = rig
    ScriptedAutomaton(platform, ["completed"])
    _Start(engine, [_Step("open_game", onFinish="sleep")])
    assert _WaitIdle(engine)["outcome"] == "completed"
    assert GAME_PID in platform.processes
    assert ("power", "sleep") in platform.calls


def test_CloseKillsAHungGameThatHasNoWindow(rig):
    engine, platform = rig
    platform.windows.clear()
    ScriptedAutomaton(platform, ["completed"])
    _Start(engine, [_Step(onFinish="close")])
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "completed", "reason": ""}
    assert GAME_PID not in platform.processes


def test_CloseFailsWhenTheGameIsNotRunning(rig):
    engine, platform = rig
    platform.windows.clear()
    del platform.processes[GAME_PID]
    ScriptedAutomaton(platform, ["completed"])
    _Start(engine, [_Step(onFinish="close")])
    assert _WaitIdle(engine)["reason"] == f"Fake-Automaton: reached EndScreen but {GAME} is not running, nothing to close"


def test_AFailedStepSaysWhenItsAutomatonSurvivedTheKill(rig):
    engine, platform = rig
    platform.processes[950] = "Fake-Automaton.exe"
    platform.unkillable.add(950)
    ScriptedAutomaton(platform, ["error"])
    _Start(engine, [_Step()])
    assert _WaitIdle(engine)["reason"] == ("Fake-Automaton: the automaton reported an error (status=error); "
                                           "couldn't close Fake-Automaton.exe (pid 950): it is still running after a "
                                           "hard kill")


def test_ARunSentWhileAnotherGoesIsRefused(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["never"])
    assert _Start(engine, [_Step()]) == {"ok": True, "accepted": "run"}
    assert _Start(engine, [_Step()]) == {"ok": False, "error": "refused", "detail": "a run is already active"}
    engine.Stop()
    _WaitIdle(engine)
    assert automaton.runs == ["abc-1"]


def test_TwoRunsSentTogetherStartOneEngine(rig):
    _engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["never", "never"])
    loaded = _engine._automatons()

    def SlowLoad():
        time.sleep(0.2)
        return loaded

    engine = RunEngine(SlowLoad, pollInterval=0)
    replies = []
    threads = [threading.Thread(target=lambda: replies.append(_Start(engine, [_Step()]))) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(reply["ok"] for reply in replies) == [False, True]
    engine.Stop()
    _WaitIdle(engine)
    assert automaton.runs == ["abc-1"]


def test_AStopSentWhileTheRunIsBeingPreparedStillStopsIt(rig):
    _engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["completed"])
    loaded = _engine._automatons()

    def StoppedWhileLoading():
        engine.Stop()
        return loaded

    engine = RunEngine(StoppedWhileLoading, pollInterval=0)
    _Start(engine, [_Step()])
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "halted", "reason": "aborted", "haltedBy": "user"}
    assert automaton.runs == []


def test_AStoppedRunStillNamesTheStepsThatFailedBeforeTheStop(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["error", "never"])
    _Start(engine, [_Step(), _Step()])
    deadline = time.monotonic() + 5
    while len(automaton.runs) < 2:
        assert time.monotonic() < deadline
        time.sleep(0.02)
    engine.Stop()
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "halted",
                                 "reason": "aborted; Fake-Automaton: the automaton reported an error (status=error)",
                                 "haltedBy": "user"}


def test_TheRunLogKeepsWhatTheLastRunLoggedUntilTheNextOne(rig, caplog):
    engine, platform = rig
    caplog.set_level("INFO")
    ScriptedAutomaton(platform, ["completed", "error"])
    _Start(engine, [_Step()])
    _WaitIdle(engine)
    reply = engine.LogReply()
    assert (reply["ok"], reply["running"]) == (True, False)
    messages = [line["msg"] for line in reply["lines"]]
    assert messages[0] == "Starting run: 1 automaton(s) queued."
    assert messages[-1] == "Run finished."
    assert all(isinstance(line["t"], float) and (line["level"] == "INFO") for line in reply["lines"])
    _Start(engine, [_Step()])
    _WaitIdle(engine)
    lines = engine.LogReply()["lines"]
    assert lines[0]["msg"] == "Starting run: 1 automaton(s) queued."
    failed = "Fake-Automaton: failed (the automaton reported an error (status=error)); moving on."
    assert ("WARNING", failed) in [(line["level"], line["msg"]) for line in lines]
    assert lines[-1]["msg"] == "Run finished."

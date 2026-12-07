"""The run engine through its public interface, against the fake automaton and an invented PC (FakePlatform): every
run is a queue that goes step by step, a failed step has its game closed and the queue goes on, the finish actions with
sleep only at the end of the queue, Stop, the stall watchdog and timeout the run is started with, and the preset
written before its step."""

from __future__ import annotations

import time

import pytest
from FakeAutomatons import FakePlatform, FakeWindow, InstallFake, ScriptedAutomaton, SetGameExe

from automaton_manager.agent.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.RunEngine import RunEngine
from automaton_manager.agent.RunSteps import RunSettings, RunStep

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


def test_AQueueRunsEveryStepAndNeverTouchesThePcsPower(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["completed", "completed"])
    assert _Start(engine, [_Step(onFinish="minimize"), _Step("open_game")]) == {"ok": True, "accepted": "run"}
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "completed", "reason": ""}
    assert len(automaton.runs) == 2
    assert ("minimize", GAME_HWND) in platform.calls
    assert not [call for call in platform.calls if call[0] == "power"]


def test_AFailedStepHasItsGameClosedAndTheQueueGoesOn(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["error", "completed"])
    _Start(engine, [_Step(onFinish="minimize"), _Step()])
    state = _WaitIdle(engine)
    assert state == {"state": "idle", "outcome": "failed",
                     "reason": "Fake-Automaton: the automaton reported an error (status=error)"}
    assert automaton.runs == ["abc-1", "abc-2"]
    assert ("close", GAME_HWND) in platform.calls
    assert ("minimize", GAME_HWND) not in platform.calls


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
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "halted", "reason": "aborted"}
    assert automaton.runs == ["abc-1"]
    assert not [call for call in platform.calls if call[0] in ("close", "power")]


def test_AQuietLogClosesTheGameAndTheAutomatonAndTheQueueGoesOn(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["never", "completed"])
    _Start(engine, [_Step(), _Step()], stallTimeout=1)
    state = _WaitIdle(engine)
    assert state == {"state": "idle", "outcome": "failed", "reason": "Fake-Automaton: no log activity for 1s"}
    assert automaton.runs == ["abc-1", "abc-2"]
    assert ("close", GAME_HWND) in platform.calls


def test_ARunPastItsTimeLimitIsClosedAndTheLastStepStillSleeps(rig):
    engine, platform = rig
    automaton = ScriptedAutomaton(platform, ["never", "completed"])
    _Start(engine, [_Step(), _Step(onFinish="sleep")], launchTimeout=1, stallTimeout=0)
    state = _WaitIdle(engine)
    assert state["outcome"] == "failed"
    assert state["reason"] == "Fake-Automaton: still running after the run time limit of 1s"
    assert automaton.runs == ["abc-1", "abc-2"]
    assert GAME_PID not in platform.processes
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


def _Calls(platform, kind: str) -> list:
    return [call for call in platform.calls if call[0] == kind]


def _WaitForCalls(platform, kind: str, count: int) -> None:
    deadline = time.monotonic() + 5
    while len(_Calls(platform, kind)) < count:
        assert time.monotonic() < deadline
        time.sleep(0.02)


def _Conf(tmp_path, launchMode: str) -> None:
    (tmp_path / "fake" / "Fake-Automaton.conf").write_text(
        f"[General]\ngame_exe=D:/Games/Fake/{GAME}\nlaunchMode={launchMode}\n", encoding="utf-8")


def test_DontChangeIsRefusedWhenTheConfOpensTheLaunchMenu(rig, tmp_path):
    engine, platform = rig
    refusal = ("Fake-Automaton: no launch mode chosen (its .conf opens the launch menu) - "
               "pick a launch mode for this entry or set one in the .conf")
    for launchMode in ("", "launch_menu", "gone"):
        _Conf(tmp_path, launchMode)
        _Start(engine, [_Step("")])
        assert engine.State()["reason"] == refusal
    assert not _Calls(platform, "plain")


def test_DontChangeStartsTheExeAsIsAndWaitsForItsOwnEndScreen(rig, tmp_path):
    engine, platform = rig
    _Conf(tmp_path, "dailies")
    # an end screen from before the launch (a run by hand) is not this step's
    ended = {"lastEnd": {"runId": None, "status": "completed", "action": "", "at": 1.0}}
    platform.running = True
    platform.pipeReplies["status"] = lambda _request: {"ok": True, "state": "idle", "run": None,
                                                       "lastEnd": ended["lastEnd"]}
    _Start(engine, [_Step("", onFinish="minimize")])
    _WaitForCalls(platform, "plain", 1)
    statusCalls = len(_Calls(platform, "pipe"))
    _WaitForCalls(platform, "pipe", statusCalls + 2)
    assert engine.IsRunning()
    ended["lastEnd"] = {"runId": None, "status": "completed", "action": "", "at": time.time()}
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "completed", "reason": ""}
    assert ("minimize", GAME_HWND) in platform.calls
    assert not _Calls(platform, "start")
    assert not [call for call in _Calls(platform, "pipe") if call[2]["op"] == "launch"]


def test_DontChangeWaitsForTheAutomatonToGoIdleAfterItsEndScreen(rig, tmp_path):
    engine, platform = rig
    _Conf(tmp_path, "dailies")
    # the end screen is up, but the automaton is still writing its end report
    reply = {"ok": True, "state": "running", "run": None, "lastEnd": None}
    platform.running = True
    platform.pipeReplies["status"] = lambda _request: dict(reply)
    _Start(engine, [_Step("", onFinish="minimize")])
    _WaitForCalls(platform, "plain", 1)
    reply["lastEnd"] = {"runId": None, "status": "completed", "action": "", "at": time.time()}
    statusCalls = len(_Calls(platform, "pipe"))
    _WaitForCalls(platform, "pipe", statusCalls + 2)
    assert engine.IsRunning()
    assert ("minimize", GAME_HWND) not in platform.calls
    reply["state"] = "idle"
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "completed", "reason": ""}
    assert ("minimize", GAME_HWND) in platform.calls


def test_ADontChangeRunThatExitsWithoutAnEndScreenHalts(rig, tmp_path):
    engine, platform = rig
    _Conf(tmp_path, "dailies")
    _Start(engine, [_Step("")])
    _WaitForCalls(platform, "plain", 1)
    [pid] = [pid for pid, name in platform.processes.items() if name == "Fake-Automaton.exe"]
    del platform.processes[pid]
    assert _WaitIdle(engine)["reason"] == "Fake-Automaton: the automaton exited without signalling EndScreen"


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

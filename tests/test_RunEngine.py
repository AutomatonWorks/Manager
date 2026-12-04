"""The run engine through its public interface, against the fake automaton and an invented PC (FakePlatform): the
queue goes step by step and halts on the first failure, the finish actions, the power action after a clean queue,
Stop, the stall watchdog, the timeout, and the preset written before its step."""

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
    settings = {"value": RunSettings(pollInterval=0)}
    engine = RunEngine(lambda: automatons, lambda: settings["value"])
    return engine, platform, settings


def _Step(mode: str = "dailies", onFinish: str = "none", **extra) -> RunStep:
    return RunStep("Fake-Automaton", "launch", mode, onFinish, **extra)


def test_AQueueRunsEveryStepThenThePowerAction(rig):
    engine, platform, settings = rig
    settings["value"] = RunSettings(pollInterval=0, whenDone="hibernate")
    automaton = ScriptedAutomaton(platform, ["completed", "completed"])
    assert engine.StartLocal([_Step(onFinish="minimize"), _Step("open_game")]) == []
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "completed", "reason": ""}
    assert len(automaton.runs) == 2
    assert ("minimize", GAME_HWND) in platform.calls
    assert platform.calls[-1] == ("power", "hibernate")


def test_TheFirstFailureHaltsTheQueueWithItsReason(rig):
    engine, platform, _settings = rig
    automaton = ScriptedAutomaton(platform, ["error", "completed"])
    engine.StartRemote([_Step(), _Step()], "abc", queue=True)
    state = _WaitIdle(engine)
    assert state["outcome"] == "halted"
    assert state["reason"] == "Fake-Automaton: the automaton reported an error (status=error)"
    assert automaton.runs == ["abc-1"]


def test_ARunOverWithoutAnEndScreenHalts(rig):
    engine, platform, _settings = rig
    ScriptedAutomaton(platform, ["silent"])
    engine.StartRemote([_Step()], "abc", queue=False)
    assert _WaitIdle(engine)["reason"] == "the automaton exited without signalling EndScreen"


def test_TheConfiguredFinishWinsOverTheOneTheAutomatonAskedFor(rig, caplog):
    engine, platform, _settings = rig
    caplog.set_level("INFO")
    ScriptedAutomaton(platform, ["completed"], asked="close")
    engine.StartRemote([_Step(onFinish="none")], "abc", queue=False)
    assert _WaitIdle(engine)["outcome"] == "completed"
    assert GAME_PID in platform.processes
    assert "the automaton asked for close in its status file - ignored" in caplog.text


def test_ClosingAGameThatSurvivesTheKillHalts(rig):
    engine, platform, _settings = rig
    platform.unkillable.add(GAME_PID)
    ScriptedAutomaton(platform, ["completed"])
    engine.StartRemote([_Step(onFinish="close")], "abc", queue=False)
    assert "still running after a hard kill" in _WaitIdle(engine)["reason"]


def test_AFinishActionWithoutAGameWindowHalts(rig):
    engine, platform, _settings = rig
    platform.windows.clear()
    ScriptedAutomaton(platform, ["completed"])
    engine.StartRemote([_Step(onFinish="minimize")], "abc", queue=False)
    assert _WaitIdle(engine)["reason"] == f"reached EndScreen but found no window of {GAME} to minimize"


def test_PreflightProblemsStopTheRunBeforeAnythingStarts(rig):
    engine, platform, _settings = rig
    assert engine.StartLocal([]) == ["No automatons are enabled."]
    assert engine.StartLocal([_Step("launch_menu"), _Step(onFinish="explode")]) == [
        "Fake-Automaton: no launch mode chosen - pick a launch mode for this entry",
        "Fake-Automaton: invalid on_finish 'explode' (expected none, minimize, close or sleep)"]
    engine.StartRemote([RunStep("Other-Automaton", "launch", "dailies")], "abc", queue=True)
    assert engine.State() == {"state": "idle", "outcome": "halted", "reason": "no known automatons in the queue"}
    assert not [call for call in platform.calls if call[0] in ("pipe", "start")]


def test_StopHaltsAtTheCurrentStepAndNeverKillsTheAutomaton(rig):
    engine, platform, _settings = rig
    automaton = ScriptedAutomaton(platform, ["never", "completed"])
    engine.StartRemote([_Step(), _Step()], "abc", queue=True)
    deadline = time.monotonic() + 5
    while not automaton.runs:
        assert time.monotonic() < deadline
        time.sleep(0.02)
    assert engine.State()["state"] == "running"
    engine.Stop()
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "halted", "reason": "aborted"}
    assert automaton.runs == ["abc-1"]
    assert not [call for call in platform.calls if call[0] in ("close", "power")]


def test_AStuckGameRunsItsFinishActionAndHaltsTheQueue(rig):
    engine, platform, settings = rig
    settings["value"] = RunSettings(pollInterval=0, stallTimeout=1)
    platform.hung.add(GAME_HWND)
    ScriptedAutomaton(platform, ["never", "completed"])
    engine.StartRemote([_Step(onFinish="close"), _Step()], "abc", queue=True)
    state = _WaitIdle(engine)
    assert state["reason"] == "Fake-Automaton: no log activity for 1s (game presumed stuck)"
    assert GAME_PID not in platform.processes


def test_AQuietLogWithAWindowStillRespondingCarriesOnUntilTheTimeout(rig, caplog):
    engine, platform, settings = rig
    settings["value"] = RunSettings(pollInterval=0, stallTimeout=1)
    caplog.set_level("INFO")
    ScriptedAutomaton(platform, ["never"])
    engine.StartRemote([_Step(timeout=2)], "abc", queue=False)
    assert _WaitIdle(engine)["reason"] == "timed out after 2s waiting for EndScreen"
    assert "the game window is still responding - carrying on" in caplog.text


def test_AClosedAutomatonIsStartedAndFollowedUntilItExits(rig):
    engine, platform, _settings = rig
    engine.StartRemote([_Step()], "abc", queue=False)
    deadline = time.monotonic() + 5
    while not [call for call in platform.calls if call[0] == "start"]:
        assert time.monotonic() < deadline
        time.sleep(0.02)
    [pid] = [pid for pid, name in platform.processes.items() if name == "Fake-Automaton.exe"]
    del platform.processes[pid]
    assert _WaitIdle(engine)["reason"] == "the automaton exited without signalling EndScreen"


def test_AQueuedPresetIsWrittenRightBeforeItsStep(rig):
    engine, platform, _settings = rig
    ScriptedAutomaton(platform, ["completed"])
    preset = {"account": "0", "values": {"PresetStage": {"type": 2, "stage": 1}}}
    engine.StartRemote([_Step(preset=preset)], "abc", queue=True)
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
    engine, platform, _settings = rig
    refusal = ("Fake-Automaton: no launch mode chosen (its .conf opens the launch menu) - "
               "pick a launch mode for this entry or set one in the .conf")
    for launchMode in ("", "launch_menu", "gone"):
        _Conf(tmp_path, launchMode)
        assert engine.StartLocal([_Step("")]) == [refusal]
    assert not _Calls(platform, "plain")


def test_DontChangeStartsTheExeAsIsAndWaitsForItsOwnEndScreen(rig, tmp_path):
    engine, platform, _settings = rig
    _Conf(tmp_path, "dailies")
    # an end screen from before the launch (a run by hand) is not this step's
    ended = {"lastEnd": {"runId": None, "status": "completed", "action": "", "at": 1.0}}
    platform.running = True
    platform.pipeReplies["status"] = lambda _request: {"ok": True, "state": "idle", "run": None,
                                                       "lastEnd": ended["lastEnd"]}
    assert engine.StartLocal([_Step("", onFinish="minimize")]) == []
    _WaitForCalls(platform, "plain", 1)
    statusCalls = len(_Calls(platform, "pipe"))
    _WaitForCalls(platform, "pipe", statusCalls + 2)
    assert engine.IsRunning()
    ended["lastEnd"] = {"runId": None, "status": "completed", "action": "", "at": time.time()}
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "completed", "reason": ""}
    assert ("minimize", GAME_HWND) in platform.calls
    assert not _Calls(platform, "start")
    assert not [call for call in _Calls(platform, "pipe") if call[2]["op"] == "launch"]


def test_ADontChangeRunThatExitsWithoutAnEndScreenHalts(rig, tmp_path):
    engine, platform, _settings = rig
    _Conf(tmp_path, "dailies")
    engine.StartLocal([_Step("")])
    _WaitForCalls(platform, "plain", 1)
    [pid] = [pid for pid, name in platform.processes.items() if name == "Fake-Automaton.exe"]
    del platform.processes[pid]
    assert _WaitIdle(engine)["reason"] == "Fake-Automaton: the automaton exited without signalling EndScreen"


def test_TheRunLogKeepsWhatTheLastRunLoggedUntilTheNextOne(rig, caplog):
    engine, platform, _settings = rig
    caplog.set_level("INFO")
    ScriptedAutomaton(platform, ["completed", "error"])
    engine.StartLocal([_Step()])
    _WaitIdle(engine)
    reply = engine.LogReply()
    assert (reply["ok"], reply["running"]) == (True, False)
    messages = [line["msg"] for line in reply["lines"]]
    assert messages[0] == "Starting run: 1 automaton(s) queued."
    assert messages[-1] == "Run finished."
    assert all(isinstance(line["t"], float) and (line["level"] == "INFO") for line in reply["lines"])
    engine.StartRemote([_Step()], "abc", queue=True)
    _WaitIdle(engine)
    lines = engine.LogReply()["lines"]
    assert lines[0]["msg"] == "Starting run: 1 automaton(s) queued."
    assert "Run finished." not in [line["msg"] for line in lines]
    assert ("ERROR", "Fix it, then run again.") == (lines[-1]["level"], lines[-1]["msg"])

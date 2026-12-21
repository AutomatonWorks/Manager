"""Dummy mode through the run engine and the agent's run order: every step runs on the dummy automaton (its pipe, its
one mode, its fake game) while the run state and the failures still name the automaton that was asked for, a debug
run never puts the PC to sleep, and a PC without the dummy built gets a halted run saying how to build it."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from FakeAutomatons import FakePlatform, FakeWindow, InstallFake, ScriptedAutomaton, SetGameExe

from automaton_manager.agent import AgentOrders, DummyRun
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs.RunEngine import RunEngine
from automaton_manager.agent.runs.RunSteps import RunSettings, RunStep

DUMMY_PIPE = r"\\.\pipe\AutomatonWorks.DummyAutomaton.remote"
DUMMY_GAME = "DummyGame.exe"
DUMMY_GAME_PID = 901
DUMMY_GAME_HWND = 88


def _InstallDummy(folder: Path) -> None:
    """What BuildDummy.py leaves in .compiled/dummy: the exe, the manifest it exports and its conf."""
    folder.mkdir(parents=True)
    (folder / "DummyAutomaton.exe").write_bytes(b"MZ")
    manifest = {
        "manifest_version": 5, "app": "DummyAutomaton", "app_version": "1.0.0", "commons_version": "1.0.0",
        "launch_modes": [{"key": "run", "label": "Dummy run", "ends_in_game": True}],
        "macros": [{"id": "run", "label": "Dummy macro"}], "locks": [], "remote_settings": {},
        "remote_api": {"protocol": 1, "pipe": DUMMY_PIPE, "ops": ["status", "launch", "macro"]},
    }
    (folder / "DummyAutomaton.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (folder / "DummyAutomaton.conf").write_text(f"[General]\ngame_exe=C:/dummy/{DUMMY_GAME}\nlaunchMode=run\n",
                                                encoding="utf-8")


@pytest.fixture
def rig(tmp_path, monkeypatch):
    exe = InstallFake(tmp_path / "fake")
    SetGameExe(exe, "D:/Games/Fake/FakeGame.exe")
    dummyFolder = tmp_path / "dummy"
    monkeypatch.setattr(DummyRun, "Folder", lambda: dummyFolder)
    platform = FakePlatform()
    platform.processes[DUMMY_GAME_PID] = DUMMY_GAME
    platform.windows.append(FakeWindow(DUMMY_GAME_HWND, "DummyGame", DUMMY_GAME_PID))
    automatons = LocalAutomatons([{"exe": str(exe)}], platform)
    return RunEngine(lambda: automatons, pollInterval=0), platform, dummyFolder


def _WaitIdle(engine: RunEngine, seconds: float = 5.0) -> dict:
    deadline = time.monotonic() + seconds
    while engine.IsRunning():
        assert time.monotonic() < deadline, "the run never ended"
        time.sleep(0.02)
    return engine.State()


def _Step(mode: str = "dailies", onFinish: str = "none") -> RunStep:
    return RunStep("Fake-Automaton", "launch", mode, onFinish)


def _Launches(platform: FakePlatform) -> list[tuple[str, str]]:
    return [(call[1], call[2]["mode"]) for call in platform.calls if (call[0] == "pipe") and (call[2]["op"] == "launch")]


def test_EveryStepRunsOnTheDummyWithItsFinishActionAndNoSleep(rig):
    engine, platform, dummyFolder = rig
    _InstallDummy(dummyFolder)
    automaton = ScriptedAutomaton(platform, ["completed", "completed"])
    engine.StartRemote([_Step(onFinish="minimize"), _Step("open_game", onFinish="sleep")], "abc",
                       RunSettings(dummy=True))
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "completed", "reason": ""}
    assert automaton.runs == ["abc-1", "abc-2"]
    assert _Launches(platform) == [(DUMMY_PIPE, "run"), (DUMMY_PIPE, "run")]
    assert ("minimize", DUMMY_GAME_HWND) in platform.calls
    assert not [call for call in platform.calls if call[0] == "power"]


def test_AFailedDummyStepNamesTheAutomatonAskedForAndStillNeverSleeps(rig):
    engine, platform, dummyFolder = rig
    _InstallDummy(dummyFolder)
    ScriptedAutomaton(platform, ["completed", "error"])
    engine.StartRemote([_Step(), _Step(onFinish="sleep")], "abc", RunSettings(dummy=True))
    assert _WaitIdle(engine) == {"state": "idle", "outcome": "failed",
                                 "reason": "Fake-Automaton: the automaton reported an error (status=error)"}
    # dummy mode turns sleep into none, and a step set to none keeps its game when it fails
    assert ("close", DUMMY_GAME_HWND) not in platform.calls
    assert not [call for call in platform.calls if call[0] == "power"]


def test_DummyModeRefusesWhatARealRunWould(rig):
    engine, platform, dummyFolder = rig
    _InstallDummy(dummyFolder)
    engine.StartRemote([_Step("launch_menu")], "abc", RunSettings(dummy=True))
    assert engine.State() == {"state": "idle", "outcome": "halted",
                              "reason": "Fake-Automaton: no launch mode chosen - pick a launch mode for this entry"}
    assert not [call for call in platform.calls if call[0] in ("pipe", "start")]


def test_TheDummyGamePlaysMuted(rig):
    engine, platform, dummyFolder = rig
    _InstallDummy(dummyFolder)
    platform.mixer[DUMMY_GAME_PID] = False
    ScriptedAutomaton(platform, ["never"])
    engine.StartRemote([_Step()], "abc", RunSettings(dummy=True))
    deadline = time.monotonic() + 5
    while not platform.mixer[DUMMY_GAME_PID]:
        assert time.monotonic() < deadline, "the dummy game was never muted"
        time.sleep(0.05)
    engine.Stop()
    _WaitIdle(engine)


def test_ARunOrderMarkedDummyOnAPcWithoutTheDummyBuiltHaltsSayingHowToBuildIt(rig):
    engine, platform, _dummyFolder = rig
    automatons = LocalAutomatons([], platform)
    order = {"order": "run", "runId": "abc", "dummy": True,
             "steps": [{"automaton": "Fake-Automaton", "kind": "launch", "target": "dailies"}]}
    assert AgentOrders.Handle(automatons, engine, order) == {"ok": True, "accepted": "run"}
    assert engine.State() == {"state": "idle", "outcome": "halted", "reason": DummyRun.NOT_BUILT}
    assert not [call for call in platform.calls if call[0] in ("pipe", "start")]

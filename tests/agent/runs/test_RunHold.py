"""A run past its time limit while its automaton is inside an uninterruptible stretch (a combat, a Hollow Zero run):
the automaton is held, the stretch finishes, and only then is the run closed; never past the grace."""

from __future__ import annotations

import time

import pytest
from FakeAutomatons import FakePlatform, FakeWindow, InstallFake, SetGameExe

from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs import StepRunner
from automaton_manager.agent.runs.RunEngine import RunEngine
from automaton_manager.agent.runs.RunSteps import RunSettings, RunStep

GAME = "FakeGame.exe"
GAME_PID = 900
STRETCH = "Hollow Zero run 2"


class BusyAutomaton:
    """Always running and inside STRETCH; once held it leaves the stretch after `finishAfter` seconds (None: never),
    or ends the run cleanly then when `completes`."""

    def __init__(self, platform: FakePlatform, finishAfter: float | None, completes: bool = False) -> None:
        self.finishAfter = finishAfter
        self.completes = completes
        self.heldAt: float | None = None
        self.runId = ""
        platform.running = True
        platform.pipeReplies["launch"] = self._Take
        platform.pipeReplies["status"] = self._Status
        platform.pipeReplies["hold"] = self._Hold

    def _Take(self, request: dict) -> dict:
        self.runId = request["runId"]
        return {"ok": True, "runId": self.runId}

    def _Hold(self, _request: dict) -> dict:
        if self.heldAt is None:
            self.heldAt = time.monotonic()
        return {"ok": True, "busy": self._Busy()}

    def _Finished(self) -> bool:
        return (self.heldAt is not None) and (self.finishAfter is not None) \
            and ((time.monotonic() - self.heldAt) >= self.finishAfter)

    def _Busy(self) -> str | None:
        return None if self._Finished() else STRETCH

    def _Status(self, _request: dict) -> dict:
        run = {"id": self.runId, "endedAt": None}
        if self.completes and self._Finished():
            lastEnd = {"runId": self.runId, "status": "completed", "action": "", "at": 2.0}
            return {"ok": True, "state": "idle", "run": {**run, "endedAt": 2.0}, "lastEnd": lastEnd, "busy": None}
        return {"ok": True, "state": "running", "run": run, "lastEnd": None, "busy": self._Busy()}


@pytest.fixture
def rig(tmp_path):
    exe = InstallFake(tmp_path / "fake")
    SetGameExe(exe, f"D:/Games/Fake/{GAME}")
    platform = FakePlatform()
    platform.processes[GAME_PID] = GAME
    platform.windows.append(FakeWindow(77, "Fake Game", GAME_PID))
    automatons = LocalAutomatons([{"exe": str(exe)}], platform)
    return RunEngine(lambda: automatons, pollInterval=0), platform


def _Run(engine: RunEngine, onFinish: str = "close") -> tuple[dict, float]:
    started = time.monotonic()
    engine.StartRemote([RunStep("Fake-Automaton", "launch", "everything", onFinish)], "abc",
                       RunSettings(launchTimeout=1, stallTimeout=0))
    deadline = started + 10
    while engine.IsRunning():
        assert time.monotonic() < deadline, "the run never ended"
        time.sleep(0.02)
    return engine.State(), time.monotonic() - started


def test_TheGameIsClosedOnlyOnceTheOpenStretchIsOver(rig):
    engine, platform = rig
    automaton = BusyAutomaton(platform, finishAfter=0.8)
    state, took = _Run(engine)
    assert state["reason"] == "Fake-Automaton: still running after the run time limit of 1s"
    assert took >= 1.8
    assert automaton.heldAt is not None
    assert GAME_PID not in platform.processes


def test_ARunThatEndsWhileHeldCountsAsCompleted(rig):
    engine, platform = rig
    BusyAutomaton(platform, finishAfter=0.3, completes=True)
    state, _ = _Run(engine, onFinish="none")
    assert state == {"state": "idle", "outcome": "completed", "reason": ""}


def test_AStretchThatNeverEndsIsCutAtTheGrace(rig, monkeypatch):
    engine, platform = rig
    monkeypatch.setattr(StepRunner, "HOLD_GRACE_SECONDS", 0.5)
    BusyAutomaton(platform, finishAfter=None)
    state, took = _Run(engine)
    assert state["outcome"] == "failed"
    assert 1.5 <= took < 5
    assert GAME_PID not in platform.processes


def test_AnAutomatonThatCannotHoldIsClosedAtTheLimit(rig):
    engine, platform = rig
    automaton = BusyAutomaton(platform, finishAfter=None)
    platform.pipeReplies["hold"] = {"ok": False, "error": "bad_request", "detail": "op"}
    state, took = _Run(engine)
    assert state["outcome"] == "failed"
    assert took < 1.5
    assert automaton.heldAt is None

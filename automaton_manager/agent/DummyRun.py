"""Dummy mode (Settings > Debug, Ultra's _start_dummy_run): the manager marks a run's order "dummy" and every step goes
to the dummy automaton built from tests/dummy (DummyAutomaton.exe, which opens DummyGame.exe) instead of the real
one, through the same engine, pipe, watchdog and finish actions. The steps pass the real preflight first, so Dummy
mode refuses what a real run would. A step keeps its kind and its finish action; its mode or macro becomes the dummy's
one, and sleep is left out: a debug run never puts the PC to sleep. The run state and the log still name the
automaton the step asked for.

The dummy lives in .compiled/dummy, beside the client exe; python tests/dummy/BuildDummy.py builds it there.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from types import SimpleNamespace

from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs.RunSteps import RunStep, StepResult
from automaton_manager.agent.runs.StepRunner import StepRunner
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

FOLDER = "dummy"
EXE = "DummyAutomaton.exe"
# the dummy's one launch mode and one macro
TARGET = "run"
NOT_BUILT = "Dummy mode: the dummy automaton is not built on this PC (python tests/dummy/BuildDummy.py)"

log = logging.getLogger("automaton_manager.run")


def Folder() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / FOLDER
    return Path(__file__).resolve().parents[2] / ".compiled" / FOLDER


def Automatons(platform: SimpleNamespace) -> LocalAutomatons | None:
    """The dummy as the run engine's automatons, its manifest read; None when it is not built."""
    exe = Folder() / EXE
    if not exe.is_file():
        return None
    dummies = LocalAutomatons([{"exe": str(exe)}], platform)
    dummies.Refresh()
    return dummies


def Step(step: RunStep, dummyId: str) -> RunStep:
    onFinish = "none" if (step.onFinish == "sleep") else step.onFinish
    return RunStep(dummyId, step.kind, TARGET, onFinish)


class DummyStepRunner:
    """The StepRunner the run engine gets in Dummy mode: each step runs on the dummy, and its result names the step
    that was asked for."""

    def __init__(self, runner: StepRunner, dummyId: str) -> None:
        self.runner = runner
        self.dummyId = dummyId

    def Run(self, step: RunStep, runId: str, isLast: bool, isFollowed: bool = False) -> StepResult:
        if step.onFinish == "sleep":
            log.warning("Dummy mode: on_finish=sleep left out, the PC stays awake.", extra=SHOWN_IN_WINDOW)
        result = self.runner.Run(Step(step, self.dummyId), runId, isLast, isFollowed)
        # the dummy has no accounts: its targeted steps count as verified, so the queue goes on as a real one would
        return StepResult(step, result.outcome, result.detail, reports=result.reports)

    def EndQueueAfterFailure(self, last: StepResult) -> None:
        if last.step.onFinish == "sleep":
            log.warning("Dummy mode: the queue ends in sleep; the PC stays awake.", extra=SHOWN_IN_WINDOW)

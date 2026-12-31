"""The agent's run engine (Ultra's client/orchestrator.py with the run plumbing of gui/mixins/run.py and
manager_runs.py): runs the steps one after another on a thread of its own, and keeps the run state the dashboard
shows (which step of how many, and how the last run ended). Every run is a queue: a failed step (an error, an
exit without an end screen, a stall, the run time limit) has its automaton closed, its game only when the step's
finish action would have closed it, and the queue goes on; the last step's finish action is the queue's end.

Two ways in, one engine, both from the manager: the dashboard's Run and a schedule, each with the timeouts the manager
keeps (shared.RunTimeouts). Only one run at a time: another one sent meanwhile is refused. Stop halts at the step in
progress: the engine stops following it and starts nothing after it, and the automaton itself is never killed. The
run's games play muted (RunMute). In Dummy mode every step runs on the dummy automaton instead (DummyRun).
"""

from __future__ import annotations

import dataclasses
import logging
import threading
import time
from collections.abc import Callable

from automaton_manager.agent import DummyRun
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.machine.AccountVpn import AccountVpn
from automaton_manager.agent.runs import RunDiagnostics
from automaton_manager.agent.runs.RunLog import RunLog
from automaton_manager.agent.runs.RunMute import RunGameImages, RunMute
from automaton_manager.agent.runs.RunReports import RunReports, StepInfo
from automaton_manager.agent.runs.RunSteps import (
    ABORTED,
    COMPLETED,
    HALT,
    Preflight,
    RunSettings,
    RunStep,
    StepResult,
    TargetLabel,
    WithFinishRules,
)
from automaton_manager.agent.runs.StepRunner import StepRunner
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

RUNNING = "running"
IDLE = "idle"
DEFAULT_POLL_SECONDS = 1.0
# how a run ended: every step went fine, some failed and the queue went on, or it stopped (Stop, preflight, crash)
FAILED = "failed"
HALTED = "halted"
ACCEPTED = {"ok": True, "accepted": "run"}
BUSY = {"ok": False, "error": "refused", "detail": "a run is already active"}

log = logging.getLogger("automaton_manager.run")


class RunEngine:
    def __init__(self, automatons: Callable[[], LocalAutomatons], pollInterval: float = DEFAULT_POLL_SECONDS,
                 vpn: AccountVpn | None = None) -> None:
        self._automatons = automatons
        self._vpn = vpn if (vpn is not None) else AccountVpn()
        # agent.json's, not the manager's: how often the automaton is asked how the run goes
        self._pollInterval = pollInterval
        self._lock = threading.Lock()
        # held from the busy check until the run's thread runs, so two run orders never start two engines
        self._startLock = threading.Lock()
        self._thread: threading.Thread | None = None
        self.stopEvent = threading.Event()
        self._state: dict = {"state": IDLE}
        self._endedAt: float | None = None
        self.haltReason = ""
        # who halted the queue: "user" for Stop, or the automaton's own StepResult.haltedBy; "" otherwise
        self.haltedBy = ""
        # "<automaton>: <why>" for every step that failed
        self.failures: list[str] = []
        self.results: list[StepResult] = []
        self.runLog = RunLog()
        self.runReports = RunReports()
        self.attachments = RunDiagnostics.Attachments()
        # set when a run ends: its games stop being muted as they show up (RunMute)
        self._runDone = threading.Event()

    def IsRunning(self) -> bool:
        return (self._thread is not None) and self._thread.is_alive()

    def State(self) -> dict:
        """{state: running, automaton, step, total} while a run goes; {state: idle, outcome?, reason?, haltedBy?} after."""
        with self._lock:
            return dict(self._state)

    def Report(self) -> dict:
        """State() as the manager gets it: a finished run says when it ended, so two that ended alike still differ."""
        with self._lock:
            ended = {} if (self._endedAt is None) else {"endedAt": self._endedAt}
            return {**self._state, **ended}

    def _SetState(self, state: dict) -> None:
        with self._lock:
            self._state = state
            self._endedAt = time.time() if (state["state"] == IDLE) else None

    def _LoadedAutomatons(self) -> LocalAutomatons:
        automatons = self._automatons()
        automatons.EnsureLoaded()
        return automatons

    def StartRemote(self, steps: list[RunStep], runId: str, settings: RunSettings) -> dict:
        """The dashboard's (or a schedule's) Run, with the PC's run options. Accepted at once: what happens to it
        shows in the run state, including a run that never started and why. Refused while another run goes."""
        with self._startLock:
            if self.IsRunning():
                log.warning("Manager run refused: a run is already active.")
                return BUSY
            # this run's own, before the slow loading below: a Stop sent meanwhile still stops it
            self.stopEvent = threading.Event()
            self._Prepare(steps, runId, settings)
            return ACCEPTED

    def _Prepare(self, steps: list[RunStep], runId: str, settings: RunSettings) -> None:
        automatons = self._LoadedAutomatons()
        known = [step for step in steps if automatons.Lookup(step.automaton) is not None]
        unknown = [step.automaton or "?" for step in steps if step not in known]
        if unknown:
            log.warning("Manager run: unknown automaton(s) %s.", ", ".join(unknown))
        if not known:
            self._Halted("no known automatons in the run")
            return
        problems = Preflight(known, automatons)
        if problems:
            log.warning("Manager run preflight failed: %s", "; ".join(problems))
            self._Halted("; ".join(problems))
            return
        known = [WithFinishRules(step, automatons) for step in known]
        if settings.dummy:
            if any(step.waitForUser for step in known):
                self._Halted("Wait for user needs a real game. Turn off Dummy mode.")
                return
            self._StartDummy(automatons, known, runId, settings)
            return
        log.info("Manager run: %s", " -> ".join(f"{step.automaton} ({step.kind} {step.target})" for step in known),
                 extra=SHOWN_IN_WINDOW)
        self._Begin(automatons, known, RunGameImages(automatons, known), runId, settings)

    def _StartDummy(self, automatons: LocalAutomatons, steps: list[RunStep], runId: str, settings: RunSettings) -> None:
        """Dummy mode: the steps that were asked for, each run on the dummy automaton (DummyRun)."""
        dummies = DummyRun.Automatons(automatons.platform)
        if dummies is None:
            log.warning(DummyRun.NOT_BUILT)
            self._Halted(DummyRun.NOT_BUILT)
            return
        dummyId = dummies.automatons[0].automatonId
        dummySteps = [DummyRun.Step(step, dummyId) for step in steps]
        problems = Preflight(dummySteps, dummies)
        if problems:
            log.warning("Manager run (DUMMY MODE) preflight failed: %s", "; ".join(problems))
            self._Halted("; ".join(problems))
            return
        log.info("Manager run (DUMMY MODE): %s", " -> ".join(f"{step.automaton} ({step.kind} {step.target})"
                                                            for step in steps), extra=SHOWN_IN_WINDOW)
        self._Begin(dummies, steps, RunGameImages(dummies, dummySteps), runId, settings)

    def Stop(self) -> None:
        """The run halts at the step it is on: its automaton is told to stop, never killed."""
        self.stopEvent.set()
        log.warning("Stop requested.")

    def LogReply(self) -> dict:
        """The dashboard's Log: what the current (or last) run has logged so far, and whether it still goes."""
        return {"ok": True, "running": self.IsRunning(), "lines": self.runLog.Lines()}

    def _Halted(self, reason: str) -> None:
        self._SetState({"state": IDLE, "outcome": HALTED, "reason": reason})

    def _Begin(self, automatons: LocalAutomatons, steps: list[RunStep], images: list[str], runId: str,
               settings: RunSettings) -> None:
        self.haltReason = ""
        self.haltedBy = ""
        self.failures = []
        self.results = []
        self.runLog.Clear()
        self.runLog.Attach()
        # before the state: whoever sees this run going never sees the last one's reports beside it
        self.runReports.Begin(runId, len(steps), settings.source)
        self._SetState({"state": RUNNING, "automaton": steps[0].automaton, "step": 1, "total": len(steps)})
        runner = StepRunner(automatons, dataclasses.replace(settings, pollInterval=self._pollInterval),
                            self.stopEvent, self._vpn, isQueue=(len(steps) > 1))
        if settings.dummy:
            runner = DummyRun.DummyStepRunner(runner, automatons.automatons[0].automatonId)
        self._runDone = threading.Event()
        RunMute(automatons.platform, images, self._runDone).Start()
        self._thread = threading.Thread(target=self._Work, args=(runner, steps, runId), name="run-engine",
                                        daemon=True)
        self._thread.start()

    def _Work(self, runner: StepRunner, steps: list[RunStep], runId: str) -> None:
        try:
            self._RunQueue(runner, steps, runId)
        except Exception as error:
            log.exception("run crashed")
            self.haltReason = f"Run crashed: {error}"
        finally:
            self._vpn.Release()
            # Stop makes the run return without a halt reason; a queue with failed steps still ran to its end
            stopped = (not self.haltReason) and self.stopEvent.is_set()
            if stopped:
                self.haltedBy = "user"
            if self.haltReason or stopped:
                outcome = HALTED
            else:
                outcome = FAILED if self.failures else COMPLETED
            halted = {"haltedBy": self.haltedBy} if self.haltedBy else {}
            self.attachments.Add(runId, {"manager.log": RunDiagnostics.ManagerLog(self.runLog.Archive())})
            self.runReports.End()
            self._SetState({"state": IDLE, "outcome": outcome, "reason": self._Reason(stopped), **halted})
            self.runLog.Detach()
            self._runDone.set()

    def _Reason(self, stopped: bool) -> str:
        """Why the run ended as it did; a stopped run still names the steps that had failed before the Stop."""
        if self.haltReason:
            return self.haltReason
        if stopped:
            return "; ".join(["aborted", *self.failures])
        return "; ".join(self.failures)

    def _RunStep(self, runner: StepRunner, steps: list[RunStep], runId: str, index: int) -> StepResult:
        step = steps[index - 1]
        isFollowed = (index < len(steps)) and (steps[index].automaton == step.automaton)
        stepId = f"{runId}-{index}"
        automaton = self._automatons().Lookup(step.automaton)
        stepLog = RunDiagnostics.StepLog(None if isinstance(runner, DummyRun.DummyStepRunner) else automaton)
        started = time.time()
        result = runner.Run(step, stepId, isLast=(index == len(steps)), isFollowed=isFollowed)
        reports = result.reports
        mode = TargetLabel(step, self._automatons())
        self.runReports.Add(index, step.automaton, mode, reports)
        if (result.outcome == COMPLETED) and step.waitForUser:
            self._SetState({**self.State(), "waitingForUser": True})
            log.info("%s: waiting for user.", step.automaton, extra=SHOWN_IN_WINDOW)
            result = runner.WaitForUser(step, stepId, steps[index])
        info = StepInfo(index, result, mode, started, automaton.manifest if automaton else None, reports)
        self.runReports.Record(info)
        self.attachments.Add(runId, RunDiagnostics.Files(info, reports, stepLog, getattr(runner, "screenshot", b"")))
        return result

    def _RunQueue(self, runner: StepRunner, steps: list[RunStep], runId: str) -> None:
        """A single Run is a queue of one. A failed step has its automaton closed and the queue goes on; the last
        step's finish action is the queue's end, taken even when that step failed."""
        total = len(steps)
        log.info("Starting run: %d automaton(s) queued.", total, extra=SHOWN_IN_WINDOW)
        result = None
        for index, step in enumerate(steps, start=1):
            if self.stopEvent.is_set():
                log.warning("Run aborted by user.")
                return
            label = step.automaton if step.account is None else f"{step.automaton} (account {step.account})"
            log.info("=== [%d/%d] %s ===", index, total, label, extra=SHOWN_IN_WINDOW)
            self._SetState({"state": RUNNING, "automaton": step.automaton, "step": index, "total": total})
            result = self._RunStep(runner, steps, runId, index)
            self.results.append(result)
            if result.outcome == COMPLETED:
                log.info("%s: done.", step.automaton, extra=SHOWN_IN_WINDOW)
                continue
            if result.outcome == ABORTED:
                log.warning("Run aborted by user.")
                return
            if result.outcome == HALT:
                self.haltReason = "; ".join([*self.failures, f"{label}: {result.detail}"])
                self.haltedBy = result.haltedBy
                log.warning("Queue halted at step %d of %d. %s: %s.", index, total, label, result.detail,
                            extra=SHOWN_IN_WINDOW)
                return
            self.failures.append(f"{label}: {result.detail or result.outcome}")
            log.warning("%s: failed (%s); moving on.", step.automaton, result.detail or result.outcome,
                        extra=SHOWN_IN_WINDOW)
        if (result is not None) and (result.outcome != COMPLETED):
            runner.EndQueueAfterFailure(result)
        # Stop pressed while the last automaton's game was being minimized or closed
        if self.stopEvent.is_set():
            log.warning("Run aborted by user.")
            return
        log.info("Run finished.", extra=SHOWN_IN_WINDOW)

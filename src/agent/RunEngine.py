"""The agent's run engine (Ultra's client/orchestrator.py with the run plumbing of gui/mixins/run.py and
manager_runs.py): runs the steps one after another, fail-fast, on a thread of its own, and keeps the run state the
dashboard shows (which step of how many, and how the last run ended).

Three ways in, one engine: the desktop window's RUN ALL (the enabled rows), and the dashboard's Run (one step) and
Run queue (the staged steps). Only a queue (or RUN ALL) that finishes cleanly does the "when all games are done"
power action. Stop halts at the step in progress: the engine stops following it and starts nothing after it, and
the automaton itself is never killed.
"""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Callable

from automaton_manager.agent.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.RunLog import RunLog
from automaton_manager.agent.RunSteps import ABORTED, COMPLETED, Preflight, RunSettings, RunStep, StepResult
from automaton_manager.agent.StepRunner import StepRunner

RUNNING = "running"
IDLE = "idle"

log = logging.getLogger("automaton_manager.run")


class RunEngine:
    def __init__(self, automatons: Callable[[], LocalAutomatons], settings: Callable[[], RunSettings]) -> None:
        self._automatons = automatons
        self._settings = settings
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self.stopEvent = threading.Event()
        self._state: dict = {"state": IDLE}
        self.haltReason = ""
        self.results: list[StepResult] = []
        self.runLog = RunLog()

    def IsRunning(self) -> bool:
        return (self._thread is not None) and self._thread.is_alive()

    def State(self) -> dict:
        """{state: running, automaton, step, total} while a run goes; {state: idle, outcome?, reason?} after."""
        with self._lock:
            return dict(self._state)

    def _SetState(self, state: dict) -> None:
        with self._lock:
            self._state = state

    def _LoadedAutomatons(self) -> LocalAutomatons:
        automatons = self._automatons()
        automatons.EnsureLoaded()
        return automatons

    def StartLocal(self, steps: list[RunStep]) -> list[str]:
        """The desktop window's RUN ALL. The problems to fix first, or none when the run started (or one already
        runs: the window's button is greyed out then)."""
        if self.IsRunning():
            return []
        automatons = self._LoadedAutomatons()
        problems = Preflight(steps, automatons)
        if not problems:
            self._Begin(automatons, steps, uuid.uuid4().hex[:16], queue=True)
        return problems

    def StartRemote(self, steps: list[RunStep], runId: str, queue: bool) -> dict:
        """The dashboard's Run (queue False) or Run queue. Accepted at once: what happens to it shows in the run
        state, including a run that never started and why."""
        what = "queue" if queue else "run"
        accepted = {"ok": True, "accepted": "run_queue" if queue else "run"}
        if self.IsRunning():
            log.warning("Manager %s ignored: a run is already active.", what)
            return accepted
        automatons = self._LoadedAutomatons()
        known = [step for step in steps if automatons.Lookup(step.automaton) is not None]
        unknown = [step.automaton or "?" for step in steps if step not in known]
        if unknown:
            log.warning("Manager %s: unknown automaton(s) %s.", what, ", ".join(unknown))
        if not known:
            self._Halted("no known automatons in the queue" if queue else "unknown automaton")
            return accepted
        problems = Preflight(known, automatons)
        if problems:
            log.warning("Manager %s preflight failed: %s", what, "; ".join(problems))
            self._Halted("; ".join(problems))
            return accepted
        if queue:
            log.info("Manager queue: %s", " -> ".join(step.automaton for step in known))
        else:
            log.info("Manager run: %s (%s %s, end %s)", known[0].automaton, known[0].kind, known[0].target,
                     known[0].onFinish)
        self._Begin(automatons, known, runId, queue)
        return accepted

    def Stop(self) -> None:
        """Same as the desktop STOP: the run halts at the step it is on instead of the automaton being killed."""
        self.stopEvent.set()
        log.warning("Stop requested; finishing the current step...")

    def Wait(self) -> None:
        """Until the current run ends (the daily queue run with no window, desktop.QueueRun)."""
        if self._thread is not None:
            self._thread.join()

    def LogReply(self) -> dict:
        """The dashboard's Log: what the current (or last) run has logged so far, and whether it still goes."""
        return {"ok": True, "running": self.IsRunning(), "lines": self.runLog.Lines()}

    def _Halted(self, reason: str) -> None:
        self._SetState({"state": IDLE, "outcome": "halted", "reason": reason})

    def _Begin(self, automatons: LocalAutomatons, steps: list[RunStep], runId: str, queue: bool) -> None:
        self.stopEvent = threading.Event()
        self.haltReason = ""
        self.results = []
        self.runLog.Clear()
        self.runLog.Attach()
        self._SetState({"state": RUNNING, "automaton": steps[0].automaton, "step": 1, "total": len(steps)})
        runner = StepRunner(automatons, self._settings(), self.stopEvent)
        self._thread = threading.Thread(target=self._Work, args=(runner, steps, runId, queue), name="run-engine",
                                        daemon=True)
        self._thread.start()

    def _Work(self, runner: StepRunner, steps: list[RunStep], runId: str, queue: bool) -> None:
        try:
            if queue:
                self._RunQueue(runner, steps, runId)
            else:
                self._RunSingle(runner, steps[0], runId)
        except Exception as error:
            log.exception("run crashed")
            self.haltReason = f"Run crashed: {error}"
        finally:
            # Stop makes the run return without a halt reason
            stopped = (not self.haltReason) and self.stopEvent.is_set()
            outcome = "halted" if (self.haltReason or stopped) else "completed"
            self._SetState({"state": IDLE, "outcome": outcome,
                            "reason": self.haltReason or ("aborted" if stopped else "")})
            self.runLog.Detach()

    def _RunSingle(self, runner: StepRunner, step: RunStep, runId: str) -> None:
        result = runner.Run(step, runId)
        self.results = [result]
        if result.outcome != COMPLETED:
            self.haltReason = result.detail or result.outcome

    def _RunQueue(self, runner: StepRunner, steps: list[RunStep], runId: str) -> None:
        total = len(steps)
        log.info("Starting run: %d automaton(s) queued.", total)
        for index, step in enumerate(steps, start=1):
            if self.stopEvent.is_set():
                log.warning("Run aborted by user.")
                return
            log.info("=== [%d/%d] %s ===", index, total, step.automaton)
            self._SetState({"state": RUNNING, "automaton": step.automaton, "step": index, "total": total})
            result = runner.Run(step, f"{runId}-{index}")
            self.results.append(result)
            if result.outcome == COMPLETED:
                log.info("%s: done.", step.automaton)
                continue
            # only a real abort reports as one: a stall sets the same flag and must keep its own reason, or the
            # dashboard would say the user stopped a run nobody touched
            if result.outcome == ABORTED:
                log.warning("Run aborted by user.")
                return
            self.haltReason = f"{step.automaton}: {result.detail or result.outcome}"
            log.error("STOPPED on %s - %s", step.automaton, result.detail or result.outcome)
            log.error("Fix it, then run again.")
            return
        # Stop pressed while the last automaton's game was being minimized or closed
        if self.stopEvent.is_set():
            log.warning("Run aborted by user.")
            return
        self._MaybeSuspend(runner)
        log.info("Run finished.")

    def _MaybeSuspend(self, runner: StepRunner) -> None:
        mode = runner.settings.whenDone
        if mode == "disable":
            return
        log.info("All games done. Power action: %s...", mode)
        try:
            runner.platform.PowerAction(mode)
        except OSError as error:
            log.error("Failed to run power action '%s': %s", mode, error)

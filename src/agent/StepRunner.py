"""One step of a run (Ultra's _run_one_inner, _wait_for_end and _failure_detail in client/orchestrator.py): write the
step's preset stage, start the automaton's run, follow it until its end screen, then do the step's finish action.

Anything but a clean finish ends the step with a reason: an end screen with status=error, an automaton that exits
without one, a stall or the run time limit. The failed step's game and automaton are closed and the engine moves on.
Sleep is the queue's end action, only ever taken after the last step. Ultra waited for the status.ini an automaton
dropped at its end screen; here the automaton's remote `status` says when the run is over and how its end screen went.
"""

from __future__ import annotations

import logging
import threading
import time

from automaton_manager.agent import GameActions, ReportMute
from automaton_manager.agent.AutomatonTracker import AutomatonTracker, RunWatch
from automaton_manager.agent.LocalAutomatons import LocalAutomaton, LocalAutomatons
from automaton_manager.agent.RunSteps import (
    ABORTED,
    COMPLETED,
    ERROR,
    EXITED,
    STALLED,
    TIMEOUT,
    RunSettings,
    RunStep,
    StepResult,
)
from automaton_manager.agent.StallWatchdog import LogPaths, LogSignature, StallWatchdog
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

MIN_POLL_SECONDS = 0.2
PRESET_SOURCE = "queue"
# how each failure starts its log lines while the game and the automaton are closed
_FAILURE_LABELS = {ERROR: "Failed", EXITED: "Exited without an end screen", STALLED: "Stalled",
                   TIMEOUT: "Run time limit reached"}

log = logging.getLogger("automaton_manager.run")


def _RefusalText(reply: dict) -> str:
    code = str(reply.get("error") or "")
    detail = str(reply.get("detail") or "")
    return f"{code}: {detail}" if (code and detail) else (detail or code or "no reason given")


def _IsPlain(step: RunStep) -> bool:
    return (step.kind == "launch") and (step.target == "")


def _Duration(seconds: int) -> str:
    return f"{seconds // 60} min" if ((seconds % 60) == 0) else f"{seconds}s"


def EndAction(step: RunStep, isLast: bool) -> str:
    """Sleep belongs to the end of the queue: on an earlier step the game is left as it is and the queue goes on."""
    if (step.onFinish == "sleep") and (not isLast):
        return "none"
    return step.onFinish


class StepRunner:
    def __init__(self, automatons: LocalAutomatons, settings: RunSettings, stopEvent: threading.Event) -> None:
        self.automatons = automatons
        self.platform = automatons.platform
        self.settings = settings
        self.stopEvent = stopEvent

    def Run(self, step: RunStep, runId: str, isLast: bool) -> StepResult:
        automaton = self.automatons.Lookup(step.automaton)
        if (automaton is None) or (not automaton.exe.is_file()):
            return StepResult(step, ERROR, f"executable not found: {step.automaton}")
        if not _IsPlain(step):
            return self._RunInner(step, automaton, runId, isLast)
        previous = ReportMute.Mute(automaton)
        try:
            return self._RunInner(step, automaton, runId, isLast)
        finally:
            ReportMute.RestoreLater(self.platform, automaton, previous)

    def _RunInner(self, step: RunStep, automaton: LocalAutomaton, runId: str, isLast: bool) -> StepResult:
        self._WritePreset(step)
        started = self._Start(step, automaton, runId)
        if isinstance(started, StepResult):
            return started
        lastEnd, outcome = self._WaitForEnd(step, automaton, started)
        if outcome == ABORTED:
            return StepResult(step, ABORTED)
        if outcome != COMPLETED:
            return self._Failed(step, automaton, outcome)
        problem = GameActions.FinishGame(self.platform, automaton, EndAction(step, isLast), lastEnd, log.info)
        if problem:
            return StepResult(step, ERROR, problem)
        return StepResult(step, COMPLETED)

    def EndQueueAfterFailure(self, last: StepResult) -> None:
        """The queue's last step failed, so its finish action never ran: the PC still goes to sleep when that was the
        queue's end. Minimize or close have nothing left to act on, the failed step's game is already closed."""
        if last.step.onFinish == "sleep":
            log.warning("The last step failed with on_finish=sleep: putting the PC to sleep.")
            self.platform.PowerAction("sleep")

    def _Start(self, step: RunStep, automaton: LocalAutomaton, runId: str) -> RunWatch | StepResult:
        """Starts the step's run: the watch that follows it, or why it could not start."""
        image = automaton.exe.name
        # already running (an earlier step's automaton), to tell an elevated relaunch apart
        alreadyRunning = self.platform.PidsByName(image)
        if _IsPlain(step):
            # "- don't change -": the exe started as is runs the launch mode its own .conf has
            since = time.time()
            try:
                pid = self.platform.StartPlain(str(automaton.exe))
            except Exception as error:
                return StepResult(step, ERROR, f"failed to launch {image}: {error}")
            log.info("Launched %s (pid %s). Waiting for EndScreen...", image, pid, extra=SHOWN_IN_WINDOW)
            return RunWatch(None, AutomatonTracker(self.platform, pid, image, alreadyRunning), since)
        try:
            reply = self.automatons.Run(step.automaton, step.kind, step.target, runId, step.pick,
                                         step.ignoreLocks)
        except Exception as error:
            return StepResult(step, ERROR, f"failed to launch {image}: {error}")
        if not reply.get("ok"):
            return StepResult(step, ERROR, f"the automaton refused the run ({_RefusalText(reply)})")
        tracker = None
        if reply.get("started"):
            tracker = AutomatonTracker(self.platform, int(reply.get("pid") or 0), image, alreadyRunning)
            log.info("Launched %s (pid %s). Waiting for EndScreen...", image, reply.get("pid"), extra=SHOWN_IN_WINDOW)
        else:
            log.info("%s took the run. Waiting for EndScreen...", step.automaton, extra=SHOWN_IN_WINDOW)
        return RunWatch(runId, tracker)

    def _WritePreset(self, step: RunStep) -> None:
        """A queued preset step's stage goes to the account right before the step's turn, not up front for the whole
        queue: the same automaton may come twice with two different stages."""
        if not step.preset:
            return
        request = {"op": "write", "account": str(step.preset.get("account", "")),
                   "values": step.preset.get("values") or {}, "source": PRESET_SOURCE}
        try:
            reply = self.automatons.Settings(step.automaton, request)
        except Exception as error:
            log.warning("queue: could not write the preset stage for %s: %s", step.automaton, error)
            return
        if not reply.get("ok"):
            log.warning("queue: could not write the preset stage for %s: %s", step.automaton, _RefusalText(reply))

    def _Failed(self, step: RunStep, automaton: LocalAutomaton, outcome: str) -> StepResult:
        # Runs nobody watches: the failed step's game and its automaton are killed so the queue can go on with a
        # clean PC. Its finish action is skipped; the queue's end action still runs after the last step.
        reason = _FAILURE_LABELS.get(outcome, outcome)
        GameActions.KillAbandonedRun(self.platform, automaton, reason, log.info, log.warning)
        return StepResult(step, outcome, self._FailureDetail(step, outcome))

    def _FailureDetail(self, step: RunStep, outcome: str) -> str:
        return {
            ERROR: "the automaton reported an error (status=error)",
            TIMEOUT: f"still running after the run time limit of {_Duration(self.settings.launchTimeout)}",
            EXITED: "the automaton exited without signalling EndScreen",
            STALLED: f"no log activity for {_Duration(self.settings.stallTimeout)}",
        }.get(outcome, outcome)

    def _Watchdog(self, automaton: LocalAutomaton) -> StallWatchdog:
        paths = LogPaths(automaton.dataDir, automaton.automatonId)
        return StallWatchdog(lambda: LogSignature(paths), max(0, self.settings.stallTimeout))

    def _Status(self, automaton: LocalAutomaton) -> dict | None:
        # a pipe that times out once is a busy app, not a verdict: asked again on the next poll
        try:
            return self.automatons.Status(automaton)
        except Exception as error:
            log.debug("status of %s failed: %s", automaton.automatonId, error)
            return None

    def _WaitForEnd(self, step: RunStep, automaton: LocalAutomaton, watch: RunWatch) -> tuple[dict | None, str]:
        poll = max(MIN_POLL_SECONDS, self.settings.pollInterval)
        # 0 turns the run time limit off
        deadline = (time.monotonic() + self.settings.launchTimeout) if self.settings.launchTimeout else None
        watchdog = self._Watchdog(automaton)
        while True:
            if self.stopEvent.is_set():
                return None, ABORTED
            if watchdog.Poll():
                return None, STALLED
            status = self._Status(automaton)
            verdict = watch.Check(status)
            if verdict is not None:
                return self._Reached(verdict, watch)
            if (deadline is not None) and (time.monotonic() >= deadline):
                return None, TIMEOUT
            self.stopEvent.wait(poll)

    @staticmethod
    def _Reached(verdict: tuple[dict | None, str], watch: RunWatch) -> tuple[dict | None, str]:
        lastEnd, outcome = verdict
        if lastEnd is not None:
            log.info("EndScreen reached (status=%s).", lastEnd.get("status"), extra=SHOWN_IN_WINDOW)
        elif watch.olderSurvivors:
            pids = ", ".join(str(pid) for pid in sorted(watch.olderSurvivors))
            log.warning("An earlier %s (pid %s) is still running - it may have turned this launch away.",
                        watch.tracker.image, pids)
        return lastEnd, outcome

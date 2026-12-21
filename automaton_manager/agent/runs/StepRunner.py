"""One step of a run (Ultra's _run_one_inner, _wait_for_end and _failure_detail in client/orchestrator.py): write the
step's preset stage, start the automaton's run, follow it until its end screen, then do the step's finish action.

Anything but a clean finish ends the step with a reason: a preset stage that could not be written, an end screen with
status=error, an automaton that exits without one, a stall or the run time limit. The failed step's automaton is
closed, its game only when the step's finish action would have closed it (never on none or minimize), and the engine
moves on. Sleep is the queue's end action, only ever taken after the last step. Ultra waited for the status.ini an
automaton dropped at its end screen; here the automaton's remote `status` says when the run is over and how its end
screen went.
"""

from __future__ import annotations

import logging
import threading
import time

from automaton_manager.agent.automatons.AutomatonTracker import AutomatonTracker, RunWatch
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomaton, LocalAutomatons
from automaton_manager.agent.games import GameActions
from automaton_manager.agent.runs.RunSteps import (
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
from automaton_manager.agent.runs.StallWatchdog import LogPaths, LogSignature, StallWatchdog
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

MIN_POLL_SECONDS = 0.2
PRESET_SOURCE = "queue"
# how each failure starts its log lines while the step's automaton (and maybe its game) is closed
_FAILURE_LABELS = {ERROR: "Failed", EXITED: "Exited without an end screen", STALLED: "Stalled",
                   TIMEOUT: "Run time limit reached"}
# finish actions whose game outlives a failed step: only a step that would close the game anyway has it closed
KEEPS_GAME = ("none", "minimize")
# how long a run past its time limit may take to finish the combat or Hollow Zero run it is in
HOLD_GRACE_SECONDS = 300

log = logging.getLogger("automaton_manager.run")


def _RefusalText(reply: dict) -> str:
    code = str(reply.get("error") or "")
    detail = str(reply.get("detail") or "")
    return f"{code}: {detail}" if (code and detail) else (detail or code or "no reason given")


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
        problem = self._WritePreset(step)
        if problem:
            return StepResult(step, ERROR, problem)
        started = self._Start(step, automaton, runId)
        if isinstance(started, StepResult):
            return started
        lastEnd, outcome = self._WaitForEnd(step, automaton, started)
        if outcome == ABORTED:
            return StepResult(step, ABORTED)
        if outcome != COMPLETED:
            return self._Failed(step, automaton, outcome, isLast)
        problem = GameActions.FinishGame(self.platform, automaton, EndAction(step, isLast), lastEnd, log.info)
        if problem:
            return StepResult(step, ERROR, problem)
        return StepResult(step, COMPLETED)

    def EndQueueAfterFailure(self, last: StepResult) -> None:
        """The queue's last step failed, so its finish action never ran: the PC still goes to sleep when that was the
        queue's end. Minimize or close have nothing left to act on: the failed step's game was left as it was, or
        closed."""
        if last.step.onFinish == "sleep":
            log.warning("The last step failed with on_finish=sleep: putting the PC to sleep.")
            self.platform.PowerAction("sleep")

    def _Start(self, step: RunStep, automaton: LocalAutomaton, runId: str) -> RunWatch | StepResult:
        """Starts the step's run: the watch that follows it, or why it could not start."""
        image = automaton.exe.name
        # already running (an earlier step's automaton), to tell an elevated relaunch apart
        alreadyRunning = self.platform.PidsByName(image)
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

    def _WritePreset(self, step: RunStep) -> str:
        """A queued preset step's stage goes to the account right before the step's turn, not up front for the whole
        queue: the same automaton may come twice with two different stages. Why it could not be written, else "": the
        step must not farm whatever stage the account had before."""
        if not step.preset:
            return ""
        request = {"op": "write", "account": str(step.preset.get("account", "")),
                   "values": step.preset.get("values") or {}, "source": PRESET_SOURCE}
        try:
            reply = self.automatons.Settings(step.automaton, request)
        except Exception as error:
            reason = str(error)
        else:
            if reply.get("ok"):
                return ""
            reason = _RefusalText(reply)
        log.warning("queue: could not write the preset stage for %s: %s", step.automaton, reason)
        return f"could not write the preset stage ({reason})"

    def _Failed(self, step: RunStep, automaton: LocalAutomaton, outcome: str, isLast: bool) -> StepResult:
        # Runs nobody watches: the failed step's automaton is killed so the queue can go on with a clean PC, and its
        # game with it only when the step would have closed it anyway. Its finish action is skipped; the queue's end
        # action still runs after the last step.
        reason = _FAILURE_LABELS.get(outcome, outcome)
        keepGame = EndAction(step, isLast) in KEEPS_GAME
        survived = GameActions.KillAbandonedRun(self.platform, automaton, reason, keepGame, log.info, log.warning)
        detail = self._FailureDetail(step, outcome)
        return StepResult(step, outcome, f"{detail}; {survived}" if survived else detail)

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
        # past the deadline: when the held automaton's open stretch must be over, None until then
        holdUntil = None
        watchdog = self._Watchdog(automaton)
        lastStatus: dict | None = None
        while True:
            if self.stopEvent.is_set():
                return None, ABORTED
            if watchdog.Poll():
                return None, STALLED
            status = self._Status(automaton)
            if (status is not None) and (status != lastStatus):
                log.debug("%s status: %s", automaton.automatonId, status)
                lastStatus = status
            verdict = watch.Check(status)
            if verdict is not None:
                return self._Reached(verdict, watch)
            if (deadline is not None) and (time.monotonic() >= deadline):
                if holdUntil is None:
                    holdUntil = self._Hold(automaton)
                if self._HoldIsOver(status, holdUntil):
                    return None, TIMEOUT
            self.stopEvent.wait(poll)

    def _Hold(self, automaton: LocalAutomaton) -> float:
        """The run time limit is past, but a combat or a Hollow Zero run killed halfway comes back asking to resume it:
        the automaton starts no new uninterruptible stretch and the open one may finish. When it must be over, 0 when
        nothing is open (or the automaton cannot hold) and it closes right away."""
        try:
            busy = self.automatons.Hold(automaton)
        except Exception as error:
            log.warning("could not ask %s to hold: %s", automaton.automatonId, error)
            return 0.0
        if not busy:
            return 0.0
        log.info("Run time limit reached during %s; letting it finish (up to %s).", busy,
                 _Duration(HOLD_GRACE_SECONDS), extra=SHOWN_IN_WINDOW)
        return time.monotonic() + HOLD_GRACE_SECONDS

    @staticmethod
    def _HoldIsOver(status: dict | None, holdUntil: float) -> bool:
        if time.monotonic() >= holdUntil:
            if holdUntil:
                log.warning("Still busy after the %s grace; closing it anyway.", _Duration(HOLD_GRACE_SECONDS),
                            extra=SHOWN_IN_WINDOW)
            return True
        # a pipe that did not answer this poll says nothing about the stretch
        return (status is not None) and (not status.get("busy"))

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

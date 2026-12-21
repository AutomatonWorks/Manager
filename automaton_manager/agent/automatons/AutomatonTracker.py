"""Following the automaton a step started until its run ends (Ultra's client/automaton_process.py and the waiting
part of client/orchestrator.py), through the automaton's remote `status`: the run with this step's id, over when its
endedAt is set, and its end screen (lastEnd) with the same id.

Started with the app closed, the automaton's pipe is not up yet: the process the agent started is followed meanwhile,
across an elevated relaunch that swaps the pid for a new process with the same exe name.
"""

from __future__ import annotations

from types import SimpleNamespace

from automaton_manager.agent.runs.RunSteps import COMPLETED, ERROR, EXITED


class AutomatonTracker:
    def __init__(self, platform: SimpleNamespace, pid: int, image: str, alreadyRunning: set[int]) -> None:
        self._platform = platform
        self.pid = pid
        self.image = image
        # an earlier step's automaton, to tell an elevated relaunch apart
        self.alreadyRunning = alreadyRunning
        # set once the automaton is known to have relaunched elevated
        self._byName = False

    def _Relaunched(self) -> bool:
        return bool(self._platform.PidsByName(self.image) - self.alreadyRunning)

    def HasExited(self) -> bool:
        if self._byName:
            return not self._Relaunched()
        return not self._platform.IsAlive(self.pid)

    def FollowRelaunch(self) -> bool:
        """Once the started pid is gone: follows a NEW process with the same exe, if one is alive. True when it does."""
        if self._byName or (not self._Relaunched()):
            return False
        self._byName = True
        return True

    def OlderSurvivors(self) -> set[int]:
        """Instances from before this launch that are still alive."""
        return self.alreadyRunning & self._platform.PidsByName(self.image)


class RunWatch:
    """Reads one step's run out of the automaton's status replies. `tracker` is None when the open app took the run
    through its pipe."""

    def __init__(self, runId: str, tracker: AutomatonTracker | None) -> None:
        self.runId = runId
        self.tracker = tracker
        self.seen = False
        # the pids of an earlier instance that may have turned this launch away, set when the step exits
        self.olderSurvivors: set[int] = set()

    def Check(self, status: dict | None) -> tuple[dict | None, str] | None:
        """(lastEnd, outcome) once the step is over, else None. `status` is None when the automaton did not answer."""
        if status is None:
            return None
        run = status.get("run") or {}
        if (status.get("state") in ("idle", "running")) and (run.get("id") == self.runId):
            self.seen = True
            if run.get("endedAt") is None:
                return None
            lastEnd = status.get("lastEnd") or {}
            if lastEnd.get("runId") != self.runId:
                return None, EXITED
            return lastEnd, _Outcome(lastEnd)
        # the app took the run and then lost it: it closed, or it was restarted
        if self.seen or (self.tracker is None):
            return None, EXITED
        return self._Exited()

    def _Exited(self) -> tuple[dict | None, str] | None:
        if self.tracker.HasExited() and (not self.tracker.FollowRelaunch()):
            self.olderSurvivors = self.tracker.OlderSurvivors()
            return None, EXITED
        return None


def _Outcome(lastEnd: dict) -> str:
    return ERROR if (lastEnd.get("status") == "error") else COMPLETED

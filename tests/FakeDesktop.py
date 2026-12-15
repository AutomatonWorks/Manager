"""The desktop window's fake backend: no agent, no server, just the state the window reads and the calls it makes,
recorded for the tests."""

from __future__ import annotations

from pathlib import Path

from automaton_manager.agent.AgentConfig import SERVER, AgentConfig
from automaton_manager.updates.ExeUpdater import ExeUpdater


class FakeBackend:
    def __init__(self, dataDir: Path) -> None:
        self.dataDir = dataDir
        self.problem = ""
        self.mode = ""
        self.running = False
        self.restarts = 0
        self.reloads = 0
        self.snapshot: list[dict] = []
        self.startedAutomatons: list[str] = []
        self.startProblem = ""
        # not the exe: no update unless a test gives it a release
        self.updater = ExeUpdater(None)
        # the local server's (context, loop) once a test gives it one: RunningServer hands it out while serving
        self.server = None
        self.phoneAccessUrl = ""

    def Start(self) -> None:
        self.mode = AgentConfig.Load(self.dataDir).mode
        self.running = True

    def Stop(self) -> None:
        self.running = False

    def Restart(self) -> None:
        self.restarts += 1
        self.Stop()
        self.Start()

    def IsRunning(self) -> bool:
        return self.running

    def IsServing(self) -> bool:
        return self.running and (self.mode != SERVER)

    def RunningServer(self):
        return self.server if self.IsServing() else None

    def IsConnected(self) -> bool:
        return False

    def Automatons(self) -> list[dict]:
        return list(self.snapshot)

    def DashboardUrl(self) -> str:
        return "http://manager.example/"

    def ReloadAutomatons(self) -> None:
        self.reloads += 1

    def StartAutomaton(self, name: str) -> str:
        self.startedAutomatons.append(name)
        return self.startProblem

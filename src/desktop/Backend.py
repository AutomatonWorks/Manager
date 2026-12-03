"""What the desktop client runs behind its window: the manager and this PC's agent (standalone), or only the agent
connected to a remote manager (server mode), on an asyncio loop of their own in a background thread. Saving a new
connection in the window restarts it."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import threading
from pathlib import Path

from automaton_manager.agent import Standalone
from automaton_manager.agent.Agent import Agent
from automaton_manager.agent.AgentConfig import SERVER, AgentConfig
from automaton_manager.agent.LocalAutomatons import LocalAutomatons
from automaton_manager.shared.AgentUrl import AgentUrlProblem

STOP_TIMEOUT_SECONDS = 10

log = logging.getLogger("automaton_manager.desktop")


def _WebUrl(managerUrl: str) -> str:
    """The dashboard of a remote manager, from the agent's socket address."""
    base = managerUrl.replace("wss://", "https://", 1).replace("ws://", "http://", 1)
    return base.split("/ws/", 1)[0].rstrip("/") + "/"


class Backend:
    def __init__(self, dataDir: Path) -> None:
        self.dataDir = dataDir
        self.agent: Agent | None = None
        self.problem = ""
        self._loop: asyncio.AbstractEventLoop | None = None
        self._main: asyncio.Task | None = None
        self._thread: threading.Thread | None = None

    def Start(self) -> None:
        config = AgentConfig.Load(self.dataDir)
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._Run, args=(config,), name="manager-backend", daemon=True)
        self._thread.start()

    def _Run(self, config: AgentConfig) -> None:
        asyncio.set_event_loop(self._loop)
        self._main = self._loop.create_task(self._Main(config))
        with contextlib.suppress(asyncio.CancelledError):
            self._loop.run_until_complete(self._main)
        self._loop.close()

    async def _Main(self, config: AgentConfig) -> None:
        self.problem = ""
        if config.mode == SERVER:
            if (config.managerUrl == "") or (config.agentToken == ""):
                self.problem = "Set the server address and the agent token"
                return
            problem = AgentUrlProblem(config.managerUrl)
            if problem != "":
                self.problem = problem
                return
            self.agent = Agent(config.managerUrl, config.agentToken, config.clientId, config.name,
                               LocalAutomatons(config.automatons))
            await self.agent.Run()
            return
        server, self.agent = Standalone.Build(self.dataDir)
        agentTask = asyncio.create_task(self.agent.Run())
        try:
            await server.serve()
        finally:
            agentTask.cancel()

    def Stop(self) -> None:
        if (self._loop is None) or (self._thread is None):
            return
        # the loop closes by itself when the backend ended on its own (server mode without a token)
        if (self._main is not None) and not self._loop.is_closed():
            with contextlib.suppress(RuntimeError):
                self._loop.call_soon_threadsafe(self._main.cancel)
        self._thread.join(STOP_TIMEOUT_SECONDS)
        self.agent = None
        self._thread = None

    def Restart(self) -> None:
        log.info("restarting with the new connection settings")
        self.Stop()
        self.Start()

    def IsConnected(self) -> bool:
        return (self.agent is not None) and self.agent.connected.is_set()

    def Automatons(self) -> list[dict]:
        return [] if (self.agent is None) else list(self.agent.snapshot)

    def DashboardUrl(self) -> str:
        config = AgentConfig.Load(self.dataDir)
        if config.mode == SERVER:
            return _WebUrl(config.managerUrl) if config.managerUrl else ""
        return Standalone.DashboardUrl(self.dataDir)

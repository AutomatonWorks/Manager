"""What the desktop client runs behind its window: the manager and this PC's agent (standalone), or only the agent
connected to a remote manager (server mode), on an asyncio loop of their own in a background thread. Saving a new
connection in the window restarts it."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import threading
from pathlib import Path

import uvicorn

from automaton_manager.agent import Standalone
from automaton_manager.agent.accounts.HoyolabAccounts import HoyolabAccounts
from automaton_manager.agent.Agent import Agent
from automaton_manager.agent.AgentConfig import SERVER, AgentConfig
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.games import GamePresence
from automaton_manager.agent.machine.AccountVpn import AccountVpn
from automaton_manager.agent.runs.RunEngine import RunEngine
from automaton_manager.server.ServerContext import ServerContext
from automaton_manager.shared import UncaughtErrors
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW
from automaton_manager.updates.ExeUpdater import ExeUpdater, RunningExe

STOP_TIMEOUT_SECONDS = 10

log = logging.getLogger("automaton_manager.desktop")


def WebUrl(managerUrl: str) -> str:
    """The dashboard of a remote manager, from the agent's socket address."""
    base = managerUrl.replace("wss://", "https://", 1).replace("ws://", "http://", 1)
    return base.split("/ws/", 1)[0].rstrip("/") + "/"


class Backend:
    def __init__(self, dataDir: Path) -> None:
        self.dataDir = dataDir
        self.agent: Agent | None = None
        self.problem = ""
        # the agent.json mode of the last Start: standalone runs the local server, server only the agent
        self.mode = ""
        self._loop: asyncio.AbstractEventLoop | None = None
        self._main: asyncio.Task | None = None
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None
        # this PC's automatons and its run engine outlive the agent: a restart (new connection) keeps them
        config = AgentConfig.Load(dataDir)
        self.automatons = LocalAutomatons(config.automatons)
        self.engine = RunEngine(lambda: self.automatons, config.pollInterval, AccountVpn(config.vpn))
        # the exe's own update: the window shows it, the agent reports it and takes the web card's Update
        self.updater = ExeUpdater(RunningExe())
        # the phone access address (the local service's or the remote server's health route), shown and opened instead
        # of localhost or the paired address; the window's phone access panel keeps it current
        self.phoneAccessUrl = ""

    def Start(self) -> None:
        if self.IsRunning():
            return
        config = AgentConfig.Load(self.dataDir)
        self.mode = config.mode
        self._loop = asyncio.new_event_loop()
        UncaughtErrors.LogLoopErrors(self._loop)
        log.debug("backend starting (%s mode)", config.mode)
        self._thread = threading.Thread(target=self._Run, args=(config,), name="manager-backend", daemon=True)
        self._thread.start()

    def _Run(self, config: AgentConfig) -> None:
        asyncio.set_event_loop(self._loop)
        self._main = self._loop.create_task(self._Main(config))
        with contextlib.suppress(asyncio.CancelledError):
            self._loop.run_until_complete(self._main)
        self._loop.close()
        log.debug("backend stopped (%s mode)", config.mode)

    async def _Main(self, config: AgentConfig) -> None:
        self.problem = ""
        if config.mode == SERVER:
            if (config.managerUrl == "") or (config.agentToken == ""):
                self.problem = "Set the server address and the agent token"
                return
            self.agent = Agent(config.managerUrl, config.agentToken, config.clientId, config.name, self.automatons,
                               HoyolabAccounts(self.dataDir), self.engine, updates=self.updater)
            await self.agent.Run()
            return
        server, self.agent = Standalone.Build(self.dataDir, automatons=self.automatons, engine=self.engine,
                                              updates=self.updater)
        self._server = server
        agentTask = asyncio.create_task(self.agent.Run())
        try:
            await server.serve()
        except SystemExit:
            # uvicorn exits when it cannot start, usually a port another program holds; its own log line says why
            self.problem = "The local server could not start (is the port in use?). The log says why."
        finally:
            self._server = None
            agentTask.cancel()

    def _EndMain(self) -> None:
        """On the backend's loop. A cancelled serve() skips uvicorn's shutdown, which leaves the listening socket
        open on Windows and the next start cannot bind the port; should_exit lets it close the socket first."""
        if self._server is not None:
            self._server.should_exit = True
        elif self._main is not None:
            self._main.cancel()

    def Stop(self) -> None:
        if (self._loop is None) or (self._thread is None):
            return
        # the loop closes by itself when the backend ended on its own (server mode without a token)
        if (self._main is not None) and not self._loop.is_closed():
            with contextlib.suppress(RuntimeError):
                self._loop.call_soon_threadsafe(self._EndMain)
        self._thread.join(STOP_TIMEOUT_SECONDS)
        self.agent = None
        self._thread = None

    def Restart(self) -> None:
        log.info("restarting with the new connection settings", extra=SHOWN_IN_WINDOW)
        self.Stop()
        self.Start()

    def IsRunning(self) -> bool:
        return (self._thread is not None) and self._thread.is_alive()

    def IsServing(self) -> bool:
        """The local server is up (standalone)."""
        return self.IsRunning() and (self.mode != SERVER)

    def RunningServer(self) -> tuple[ServerContext, asyncio.AbstractEventLoop] | None:
        """The local server's context and the loop it runs on, once it has started (standalone); None otherwise.
        Coroutines for the context go to that loop (asyncio.run_coroutine_threadsafe)."""
        server, loop = self._server, self._loop
        if (server is None) or (loop is None) or loop.is_closed() or (not server.started):
            return None
        return server.config.app.state.context, loop

    def ReloadAutomatons(self) -> None:
        """agent.json's automatons changed in the window: the running agent takes the new list without dropping its
        link (or, standalone, its server)."""
        automatons = LocalAutomatons(AgentConfig.Load(self.dataDir).automatons)
        agent, loop = self.agent, self._loop
        if (agent is None) or (loop is None) or loop.is_closed():
            self.automatons = automatons
            return

        async def Swap() -> None:
            await asyncio.to_thread(automatons.Refresh)
            self.automatons = automatons
            agent.automatons = automatons

        # the loop may be closing right now (Stop from another click); the next Start reads agent.json anyway
        with contextlib.suppress(RuntimeError):
            asyncio.run_coroutine_threadsafe(Swap(), loop)

    def IsConnected(self) -> bool:
        return (self.agent is not None) and self.agent.connected.is_set()

    def Automatons(self) -> list[dict]:
        return [] if (self.agent is None) else list(self.agent.snapshot)

    def DashboardUrl(self) -> str:
        if self.phoneAccessUrl:
            return self.phoneAccessUrl
        config = AgentConfig.Load(self.dataDir)
        if config.mode == SERVER:
            return WebUrl(config.managerUrl) if config.managerUrl else ""
        return Standalone.DashboardUrl(self.dataDir)

    def StartAutomaton(self, name: str) -> str:
        """Starts the automaton beside its open game (the row's Start automaton); "" when it started, else why not."""
        automaton = self.automatons.Lookup(name)
        if automaton is None:
            return f"unknown automaton '{name}'"
        return GamePresence.StartAutomaton(self.automatons.platform, automaton)

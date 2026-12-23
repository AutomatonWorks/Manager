"""Standalone mode: this PC hosts the manager and its own agent connects to it as the only client.

Same server, same protocol and same web UI as the server mode; nothing here is standalone-only beyond wiring the
two together. The server listens on localhost only.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import uvicorn

from automaton_manager.agent.accounts.HoyolabAccounts import HoyolabAccounts
from automaton_manager.agent.Agent import Agent
from automaton_manager.agent.AgentConfig import AgentConfig
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.machine.AccountVpn import AccountVpn
from automaton_manager.agent.runs.RunEngine import RunEngine
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.updates.ExeUpdater import ExeUpdater

LOCAL_HOST = "127.0.0.1"
# what the window shows and opens: the server still binds LOCAL_HOST, and browsers fall back to it from ::1
DASHBOARD_HOST = "localhost"

# open sockets (the agent's, a dashboard's) cannot hold a stop or a restart back longer than this
SHUTDOWN_TIMEOUT_SECONDS = 3


def Build(dataDir: Path, port: int | None = None, automatons: LocalAutomatons | None = None,
          engine: RunEngine | None = None, updates: ExeUpdater | None = None) -> tuple[uvicorn.Server, Agent]:
    """`automatons`, `engine` and `updates`: the desktop client's own, which outlive this agent; built here otherwise
    (no updates: only the desktop exe updates itself)."""
    serverConfig = ServerConfig.Load(dataDir)
    agentConfig = AgentConfig.Load(dataDir)
    listenPort = serverConfig.port if port is None else port
    # log_config=None: the app's own logging (and the desktop window's log box) gets uvicorn's lines too
    server = uvicorn.Server(uvicorn.Config(CreateApp(serverConfig, dataDir), host=LOCAL_HOST, port=listenPort,
                                           log_config=None, proxy_headers=False,
                                           timeout_graceful_shutdown=SHUTDOWN_TIMEOUT_SECONDS))
    local = automatons if (automatons is not None) else LocalAutomatons(agentConfig.automatons)
    if engine is None:
        engine = RunEngine(lambda: local, agentConfig.pollInterval, AccountVpn(agentConfig.vpn))
    agent = Agent(f"ws://{LOCAL_HOST}:{listenPort}/ws/agent", serverConfig.agentToken, agentConfig.clientId,
                  agentConfig.name, local, HoyolabAccounts(dataDir), engine, updates=updates)
    return server, agent


def DashboardUrl(dataDir: Path) -> str:
    return f"http://{DASHBOARD_HOST}:{ServerConfig.Load(dataDir).port}/"


async def RunStandalone(dataDir: Path, port: int | None = None) -> None:
    # imported here: it lives with the Windows modules, which the Linux standalone never loads
    from automaton_manager.agent.windows import Firewall

    # video calls take inbound UDP in this process
    Firewall.EnsureInBackground()
    server, agent = Build(dataDir, port)
    agentTask = asyncio.create_task(agent.Run())
    try:
        await server.serve()
    finally:
        agentTask.cancel()

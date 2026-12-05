"""Entry point.

  serve        server mode: the manager for every client of the house (the Pi today)
  standalone   this PC hosts the manager and is its only client
  agent        this PC is a client of a remote manager (managerUrl and agentToken in agent.json)
  pair         ask a remote manager to let this PC in with a PIN; writes agent.json for `agent`
  desktop      the Windows tray client: standalone or agent, as chosen in its window
  run-queue    the desktop window's whole queue, once (the daily task of its Schedule menu)
  reset-password  the forgotten-password way back in; also wipes stored credentials
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import threading
from pathlib import Path

import uvicorn

from automaton_manager import VERSION
from automaton_manager.agent import Pairing
from automaton_manager.agent.Agent import Agent
from automaton_manager.agent.AgentConfig import SERVER, AgentConfig
from automaton_manager.agent.HoyolabAccounts import HoyolabAccounts
from automaton_manager.agent.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.RunEngine import RunEngine
from automaton_manager.agent.Standalone import RunStandalone
from automaton_manager.auth.Reset import ResetLogin
from automaton_manager.desktop.Desktop import RunDesktop
from automaton_manager.desktop.QueueRun import RunQueue
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.shared import Discovery
from automaton_manager.shared.DataDir import DefaultDataDir
from automaton_manager.shared.JsonConfig import ConfigUnreadable


def _Arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="automaton-manager", description=f"Automaton Manager {VERSION}")
    parser.add_argument("--data-dir", type=Path, default=None, help="where settings and stores live")
    modes = parser.add_subparsers(dest="mode", required=True)
    serve = modes.add_parser("serve", help="run the manager server")
    serve.add_argument("--host", default=None, help="listen address (server.json host by default)")
    serve.add_argument("--port", type=int, default=None, help="listen port (server.json port by default)")
    standalone = modes.add_parser("standalone", help="host the manager here, with this PC as its only client")
    standalone.add_argument("--port", type=int, default=None, help="listen port (server.json port by default)")
    modes.add_parser("agent", help="connect this PC to a remote manager")
    pair = modes.add_parser("pair", help="join a remote manager with a PIN approved on its dashboard")
    pair.add_argument("server_url", help="the manager's address, such as automanager.example.com or http://host:8420")
    desktop = modes.add_parser("desktop", help="the Windows tray client (standalone or connected to a server)")
    desktop.add_argument("--minimized", action="store_true", help="start in the tray, without the window")
    modes.add_parser("run-queue", help="run the desktop window's queue once (handed to the window when it is open)")
    modes.add_parser("reset-password",
                     help="forget the dashboard password, every login and every stored credential (HoYoLAB)")
    return parser.parse_args(argv)


def _ResetPassword(dataDir: Path) -> int:
    ResetLogin(dataDir)
    print("Dashboard password, logins and stored credentials removed. The next visit to the dashboard sets a new "
          "password; saved HoYoLAB accounts have to be added again.")
    return 0


def _Serve(dataDir: Path, host: str | None, port: int | None) -> int:
    config = ServerConfig.Load(dataDir)
    listenPort = port or config.port
    stopDiscovery = Discovery.StartResponder(Discovery.PublicPort(listenPort))
    try:
        # proxy_headers off: the login lockout must count the real peer, not an address a client can claim
        # (routes.Auth)
        uvicorn.run(CreateApp(config, dataDir), host=host or config.host, port=listenPort, proxy_headers=False)
    finally:
        stopDiscovery()
    return 0


def _RunAgent(dataDir: Path) -> int:
    config = AgentConfig.Load(dataDir)
    if (config.managerUrl == "") or (config.agentToken == ""):
        print(f"Set managerUrl and agentToken in {dataDir / 'agent.json'} first.", file=sys.stderr)
        return 2
    # imported here: it lives with the Windows modules, which the other modes never load
    from automaton_manager.agent.windows import Firewall

    # video calls take inbound UDP in this process
    Firewall.EnsureInBackground()
    automatons = LocalAutomatons(config.automatons)
    engine = RunEngine(lambda: automatons, lambda: AgentConfig.Load(dataDir).ToRunSettings())
    agent = Agent(config.managerUrl, config.agentToken, config.clientId, config.name, automatons,
                  HoyolabAccounts(dataDir), engine)
    asyncio.run(agent.Run())
    return 0


def _ShowPin(pin: str) -> None:
    print(f"PIN: {pin}")
    print("Type it in the dashboard to approve this PC")


def _Pair(dataDir: Path, serverUrl: str) -> int:
    config = AgentConfig.Load(dataDir)
    try:
        result = Pairing.RequestPairing(serverUrl, config.clientId, config.name, _ShowPin, threading.Event())
    except Pairing.PairingFailed as error:
        print(error, file=sys.stderr)
        return 1
    if result is None:
        return 1
    config.mode = SERVER
    config.managerUrl = result.agentUrl
    config.agentToken = result.agentToken
    config.Save(dataDir)
    print(f"Approved. Saved to {dataDir / 'agent.json'}; start the agent with `automaton-manager agent`.")
    return 0


def Main(argv: list[str] | None = None) -> int:
    arguments = _Arguments(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    dataDir = arguments.data_dir or DefaultDataDir()
    try:
        if arguments.mode == "serve":
            return _Serve(dataDir, arguments.host, arguments.port)
        if arguments.mode == "standalone":
            asyncio.run(RunStandalone(dataDir, arguments.port))
            return 0
        if arguments.mode == "desktop":
            return RunDesktop(dataDir, arguments.minimized, sys.argv[1:] if (argv is None) else argv)
        if arguments.mode == "run-queue":
            return RunQueue(dataDir, sys.argv[1:] if (argv is None) else argv)
        if arguments.mode == "reset-password":
            return _ResetPassword(dataDir)
        if arguments.mode == "pair":
            return _Pair(dataDir, arguments.server_url)
        return _RunAgent(dataDir)
    except ConfigUnreadable as error:
        print(f"Cannot read the settings, fix or delete the file: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 0

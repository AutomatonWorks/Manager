"""Builds the FastAPI app: the shared context is assigned here, once, and every route module only reads it."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from automaton_manager import VERSION
from automaton_manager.server.AgentLinks import AgentLinks
from automaton_manager.server.ClientRegistry import ClientRegistry
from automaton_manager.server.routes import AgentSocket, Clients, Commands, Health, Zzz
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.server.ServerContext import ServerContext

# the built web app (pnpm build in web/); absent in a checkout that never built it
WEB_DIR = Path(__file__).resolve().parent.parent / "webui"


def CreateApp(config: ServerConfig, dataDir: Path, webDir: Path = WEB_DIR) -> FastAPI:
    app = FastAPI(title="Automaton Manager", version=VERSION)
    app.state.context = ServerContext(config=config, registry=ClientRegistry(dataDir), links=AgentLinks(),
                                      dataDir=dataDir)
    app.include_router(Health.router)
    app.include_router(Clients.router)
    app.include_router(AgentSocket.router)
    app.include_router(Commands.router)
    app.include_router(Zzz.router)
    if webDir.is_dir():
        app.mount("/", StaticFiles(directory=webDir, html=True), name="web")
    return app

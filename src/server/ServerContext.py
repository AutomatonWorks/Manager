"""Everything the routes share. Built once in App.CreateApp and reached from a request or a socket."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request, WebSocket

from automaton_manager.server.ClientRegistry import ClientRegistry
from automaton_manager.server.ServerConfig import ServerConfig


@dataclass
class ServerContext:
    config: ServerConfig
    registry: ClientRegistry


def FromRequest(request: Request) -> ServerContext:
    return request.app.state.context


def FromSocket(socket: WebSocket) -> ServerContext:
    return socket.app.state.context

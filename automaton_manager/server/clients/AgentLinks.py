"""The open sockets of the connected agents, to send them orders and wait for the replies (on the server's loop)."""

from __future__ import annotations

import asyncio
import itertools

from fastapi import WebSocket

from automaton_manager.shared import WireProtocol


class ClientOffline(Exception):
    pass


class AgentLinks:
    def __init__(self) -> None:
        self._sockets: dict[str, WebSocket] = {}
        self._pending: dict[int, asyncio.Future] = {}
        self._ids = itertools.count(1)

    def Attach(self, clientId: str, socket: WebSocket) -> None:
        self._sockets[clientId] = socket

    def Detach(self, clientId: str, socket: WebSocket) -> None:
        if self._sockets.get(clientId) is socket:
            del self._sockets[clientId]

    def IsConnected(self, clientId: str) -> bool:
        return clientId in self._sockets

    async def Order(self, clientId: str, order: dict, timeoutSeconds: float) -> dict:
        """The agent's reply; ClientOffline when it is not connected, TimeoutError when it never answers."""
        return await self.Request(clientId, WireProtocol.COMMAND, order, timeoutSeconds)

    async def Request(self, clientId: str, verb: str, data: dict, timeoutSeconds: float) -> dict:
        """Sends a verb whose reply carries the same id (COMMAND, VIDEO_OFFER) and waits for that reply."""
        socket = self._sockets.get(clientId)
        if socket is None:
            raise ClientOffline(clientId)
        orderId = next(self._ids)
        future = asyncio.get_running_loop().create_future()
        self._pending[orderId] = future
        try:
            await socket.send_text(WireProtocol.Encode(verb, data, orderId))
            return await asyncio.wait_for(future, timeoutSeconds)
        finally:
            self._pending.pop(orderId, None)

    async def Tell(self, clientId: str, verb: str, data: dict) -> None:
        """A message with no reply; nothing happens when the agent is not connected."""
        socket = self._sockets.get(clientId)
        if socket is not None:
            await socket.send_text(WireProtocol.Encode(verb, data))

    def Resolve(self, orderId, reply) -> None:
        future = self._pending.get(orderId)
        if (future is not None) and (not future.done()):
            future.set_result(reply if isinstance(reply, dict) else {"ok": False, "error": "failed",
                                                                     "detail": "the agent sent no reply"})

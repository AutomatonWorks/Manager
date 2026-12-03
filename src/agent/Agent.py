"""The client agent: dials the manager, introduces itself and keeps the link alive.

The agent always opens the connection (clients sit behind NAT and are often asleep). A lost link is retried with a
growing wait, reset after every successful session. A rejection (token or protocol) is retried too, slowly: the
user may fix the manager side without restarting this PC's agent.
"""

from __future__ import annotations

import asyncio
import logging

from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed, InvalidStatus

from automaton_manager import VERSION
from automaton_manager.shared import WireProtocol

HEARTBEAT_SECONDS = 15
FIRST_RETRY_SECONDS = 1
MAX_RETRY_SECONDS = 30
WELCOME_TIMEOUT_SECONDS = 10

log = logging.getLogger("automaton_manager.agent")


class Rejected(Exception):
    pass


class Agent:
    def __init__(self, url: str, token: str, clientId: str, name: str) -> None:
        self.url = url
        self.token = token
        self.clientId = clientId
        self.name = name
        self.connected = asyncio.Event()

    async def Run(self) -> None:
        """Runs until cancelled."""
        wait = FIRST_RETRY_SECONDS
        while True:
            try:
                await self._Session()
                wait = FIRST_RETRY_SECONDS
            except (OSError, ConnectionClosed, TimeoutError, ValueError) as error:
                log.info("manager link down (%s); retrying in %d s", error, wait)
            except InvalidStatus as error:
                log.warning("manager refused the connection (HTTP %d): check the agent token",
                            error.response.status_code)
                wait = MAX_RETRY_SECONDS
            except Rejected as error:
                log.warning("manager refused this agent: %s", error)
                wait = MAX_RETRY_SECONDS
            finally:
                self.connected.clear()
            await asyncio.sleep(wait)
            wait = min(wait * 2, MAX_RETRY_SECONDS)

    async def _Session(self) -> None:
        headers = {"Authorization": f"Bearer {self.token}"}
        async with connect(self.url, additional_headers=headers) as socket:
            await self._Introduce(socket)
            self.connected.set()
            log.info("connected to the manager at %s", self.url)
            while True:
                await asyncio.sleep(HEARTBEAT_SECONDS)
                await socket.send(WireProtocol.Encode(WireProtocol.HEARTBEAT))

    async def _Introduce(self, socket: ClientConnection) -> None:
        hello = {"protocol": WireProtocol.PROTOCOL_VERSION, "clientId": self.clientId, "name": self.name,
                 "version": VERSION}
        await socket.send(WireProtocol.Encode(WireProtocol.HELLO, hello))
        reply = WireProtocol.Decode(await asyncio.wait_for(socket.recv(), WELCOME_TIMEOUT_SECONDS))
        if reply.verb == WireProtocol.REJECTED:
            raise Rejected((reply.data or {}).get("reason", "no reason given"))
        if reply.verb != WireProtocol.WELCOME:
            raise Rejected(f"expected welcome, got {reply.verb}")

"""The socket client agents dial into: token in the Authorization header, then HELLO, then heartbeats.

Close codes: 4401 bad token, 4400 bad or missing HELLO, 4426 protocol version the manager does not speak.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import sqlite3
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from automaton_manager import VERSION
from automaton_manager.hoyolab import NotesService
from automaton_manager.server import ServerContext
from automaton_manager.server.clients import AccountArrival, RunAlerts
from automaton_manager.shared import WireProtocol

HELLO_TIMEOUT_SECONDS = 10
CLOSE_BAD_TOKEN = 4401
CLOSE_BAD_HELLO = 4400
CLOSE_PROTOCOL = 4426

log = logging.getLogger("automaton_manager.server")
router = APIRouter()
# the notes cycles started by an accounts push, held so they are not collected mid-run
_refreshes: set[asyncio.Task] = set()


def _HasToken(socket: WebSocket, expected: str) -> bool:
    presented = socket.headers.get("authorization", "").removeprefix("Bearer ")
    return secrets.compare_digest(presented.encode(), expected.encode())


def _HelloProblem(hello: WireProtocol.Message) -> str:
    if hello.verb != WireProtocol.HELLO or not isinstance(hello.data, dict):
        return "the first message must be hello"
    for key in ("clientId", "name", "version"):
        value = hello.data.get(key)
        if not isinstance(value, str) or value == "":
            return f"hello is missing {key}"
    return ""


async def _Reject(socket: WebSocket, code: int, reason: str) -> None:
    log.warning("agent rejected: %s", reason)
    await socket.send_text(WireProtocol.Encode(WireProtocol.REJECTED, {"reason": reason}))
    await socket.close(code=code)


@router.websocket("/ws/agent")
async def AgentSocket(socket: WebSocket) -> None:
    context = ServerContext.FromSocket(socket)
    if not _HasToken(socket, context.config.agentToken):
        log.warning("agent refused: wrong token")
        await socket.close(code=CLOSE_BAD_TOKEN)
        return
    await socket.accept()
    try:
        hello = WireProtocol.Decode(await asyncio.wait_for(socket.receive_text(), HELLO_TIMEOUT_SECONDS))
    except (TimeoutError, ValueError) as error:
        await _Reject(socket, CLOSE_BAD_HELLO, f"no valid hello: {error}")
        return
    problem = _HelloProblem(hello)
    if problem != "":
        await _Reject(socket, CLOSE_BAD_HELLO, problem)
        return
    if hello.data.get("protocol") != WireProtocol.PROTOCOL_VERSION:
        await _Reject(socket, CLOSE_PROTOCOL, f"protocol {hello.data.get('protocol')} is not "
                      f"{WireProtocol.PROTOCOL_VERSION}; update Automaton Manager on this PC")
        return
    await _Serve(socket, context, hello.data)


def _Update(data: object) -> dict | None:
    """Only the fields the web shows, as text: the agent's report goes straight to every dashboard."""
    if (not isinstance(data, dict)) or not isinstance(data.get("available"), str):
        return None
    update = {"available": data["available"], "state": str(data.get("state", "idle"))}
    if isinstance(data.get("error"), str):
        update["error"] = data["error"]
    return update


async def _RunEvent(context: ServerContext.ServerContext, clientId: str, state: dict) -> None:
    if context.registry.SetRunState(clientId, state):
        await RunAlerts.RunEnded(context.push.Notify, clientId, context.registry.Name(clientId), state)


async def _Accounts(context: ServerContext.ServerContext, clientId: str, pushed: dict) -> None:
    accounts = pushed.get("accounts") or []
    accounts = accounts if isinstance(accounts, list) else []
    saved = pushed.get("saved") is True
    context.registry.SetAccountGames(clientId, accounts)
    # encrypted file I/O: off the event loop
    changed = await asyncio.to_thread(AccountArrival.MergeFromClient, context, clientId, accounts, saved)
    if changed:
        # a newly paired PC or a new login shows its cards now, not at the next poll
        task = asyncio.create_task(NotesService.RunCycle(context.notes))
        _refreshes.add(task)
        task.add_done_callback(_refreshes.discard)


async def _SaveReport(context: ServerContext.ServerContext, clientId: str, message: WireProtocol.Message) -> None:
    if not isinstance(message.data, dict):
        return
    save = (context.registry.SetRunReport if message.verb == WireProtocol.RUN_REPORT
            else context.registry.history.AddChunk)
    try:
        await asyncio.to_thread(save, clientId, message.data)
    except sqlite3.Error:
        log.exception("Could not save queue history for %s", clientId)


async def _Received(context: ServerContext.ServerContext, clientId: str, message: WireProtocol.Message) -> None:
    context.registry.Touch(clientId)
    if message.verb == WireProtocol.AUTOMATONS:
        context.registry.SetAutomatons(clientId, message.data if isinstance(message.data, list) else [])
    elif message.verb == WireProtocol.RUN_EVENT:
        await _RunEvent(context, clientId, message.data if isinstance(message.data, dict) else {})
    elif message.verb in (WireProtocol.RUN_REPORT, WireProtocol.RUN_ARTIFACT):
        await _SaveReport(context, clientId, message)
    elif message.verb == WireProtocol.UPDATE:
        context.registry.SetUpdate(clientId, _Update(message.data))
    elif message.verb in (WireProtocol.COMMAND_RESULT, WireProtocol.VIDEO_ANSWER):
        context.links.Resolve(message.requestId, message.data)
    elif message.verb == WireProtocol.VIDEO_ENDED:
        ended = message.data if isinstance(message.data, dict) else {}
        context.video.Ended(str(ended.get("streamId", "")), str(ended.get("reason", "")))
    elif message.verb == WireProtocol.ACCOUNTS:
        await _Accounts(context, clientId, message.data if isinstance(message.data, dict) else {})


async def _Serve(socket: WebSocket, context: ServerContext.ServerContext, hello: dict) -> None:
    mac, ip = hello.get("mac"), hello.get("ip")
    record = context.registry.Connect(hello["clientId"], hello["name"], hello["version"],
                                      mac if isinstance(mac, str) else "", ip if isinstance(ip, str) else "",
                                      hello.get("power"))
    context.links.Attach(record.clientId, socket)
    features = hello.get("features")
    features = features if isinstance(features, list) else []
    record.reportsRuns = WireProtocol.FEATURE_RUN_REPORT in features
    context.video.AgentJoined(record.clientId, features)
    log.info("agent %s (%s) connected", record.name, record.clientId)
    welcome = {"protocol": WireProtocol.PROTOCOL_VERSION, "serverTime": time.time(), "version": VERSION}
    try:
        await socket.send_text(WireProtocol.Encode(WireProtocol.WELCOME, welcome))
        while True:
            await _Received(context, record.clientId, WireProtocol.Decode(await socket.receive_text()))
    except WebSocketDisconnect:
        pass
    except ValueError as error:
        log.warning("agent %s sent a malformed message: %s", record.name, error)
        await socket.close(code=CLOSE_BAD_HELLO)
    finally:
        context.links.Detach(record.clientId, socket)
        if not context.links.IsConnected(record.clientId):
            context.video.AgentLeft(record.clientId)
        context.registry.Disconnect(record)
        log.info("agent %s (%s) left", record.name, record.clientId)

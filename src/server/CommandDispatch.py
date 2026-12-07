"""The dashboard's orders for one PC, turned into the agent's order and sent (Ultra's dispatch_command), shared by
routes.Commands and the scheduler (schedules.Scheduler). With wake, a client that is not connected is woken first
(server.WakeOnLan) and waited for.

Raises HTTPException: 422 for a malformed command, 400 / 502 when waking fails, 504 when the woken client never comes
online, 409 when the PC is not connected, 504 when it never answers.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid

from fastapi import HTTPException

from automaton_manager.agent.RunSteps import FINISH_ACTIONS
from automaton_manager.server.AgentLinks import ClientOffline
from automaton_manager.server.ServerContext import ServerContext
from automaton_manager.server.SettingsAudit import RecordWrite
from automaton_manager.server.WakeOnLan import WakeClient
from automaton_manager.shared import StagePick

DEFAULT_TIMEOUT = 30.0
DEFAULT_WAKE_TIMEOUT = 90
WAKE_POLL_SECONDS = 1

log = logging.getLogger("automaton_manager.server")


def _Text(data: dict, key: str) -> str:
    value = data.get(key)
    if (not isinstance(value, str)) or (value == ""):
        raise HTTPException(422, f"{key} is missing")
    return value


def _Finish(data: dict) -> str:
    value = data.get("onFinish") or "none"
    if value not in FINISH_ACTIONS:
        raise HTTPException(422, f"onFinish must be one of {', '.join(FINISH_ACTIONS)}")
    return value


def _WithIgnoreLocks(order: dict, data: dict) -> dict:
    if data.get("ignoreLocks") is True:
        order["ignoreLocks"] = True
    return order


def _RunOrder(data: dict) -> dict:
    automaton = _Text(data, "automaton")
    runId = uuid.uuid4().hex[:16]
    if "mode" in data:
        if "pick" in data:
            raise HTTPException(422, "only a macro takes a pick")
        order = {"order": "run", "automaton": automaton, "kind": "launch", "target": _Text(data, "mode"),
                 "runId": runId, "onFinish": _Finish(data)}
        return _WithIgnoreLocks(order, data)
    order = {"order": "run", "automaton": automaton, "kind": "macro", "target": _Text(data, "macro"), "runId": runId,
             "onFinish": _Finish(data)}
    _WithIgnoreLocks(order, data)
    if "pick" in data:
        try:
            order["pick"] = StagePick.Check(data["pick"])
        except StagePick.BadPick as error:
            raise HTTPException(422, str(error)) from error
    return order


def _QueueOrder(data: dict) -> dict:
    queue = data.get("queue")
    if not isinstance(queue, list):
        raise HTTPException(422, "queue is missing")
    steps = []
    for raw in queue:
        if not isinstance(raw, dict):
            raise HTTPException(422, "a queue step is not an object")
        step = {"automaton": _Text(raw, "automaton"), "mode": _Text(raw, "mode"), "onFinish": _Finish(raw)}
        if isinstance(raw.get("preset"), dict):
            step["preset"] = raw["preset"]
        steps.append(_WithIgnoreLocks(step, raw))
    return {"order": "runQueue", "queue": steps, "runId": uuid.uuid4().hex[:16]}


def _Order(action: str, data: dict) -> dict:
    if action == "run":
        return _RunOrder(data)
    if action == "run_queue":
        return _QueueOrder(data)
    if action == "stop":
        return {"order": "stop"}
    if action == "close_game":
        return {"order": "closeGame", "automaton": _Text(data, "automaton")}
    if action == "start_automaton":
        return {"order": "startAutomaton", "automaton": _Text(data, "automaton")}
    if action == "settings":
        request = data.get("request")
        if not isinstance(request, dict):
            raise HTTPException(422, "request is missing")
        return {"order": "settings", "automaton": _Text(data, "automaton"), "request": request}
    if action == "refresh":
        return {"order": "refresh"}
    if action == "get_log":
        return {"order": "getLog"}
    if action == "export_gacha":
        return {"order": "exportGacha", "game": _Text(data, "game")}
    if action == "gacha_result":
        return {"order": "gachaResult"}
    if action == "game_audio":
        return _GameAudioOrder(data)
    raise HTTPException(422, f"unknown action {action}")


def _GameAudioOrder(data: dict) -> dict:
    order = {"order": "gameAudio", "automaton": _Text(data, "automaton")}
    if "mute" in data:
        if not isinstance(data["mute"], bool):
            raise HTTPException(422, "mute is not true or false")
        order["mute"] = data["mute"]
    return order


async def _WakeAndWait(context: ServerContext, clientId: str, action: str, wakeTimeout: float) -> None:
    mac = WakeClient(context, clientId)
    log.info("waking %s (%s) then dispatching %s", clientId, mac, action)
    deadline = time.monotonic() + wakeTimeout
    while (time.monotonic() < deadline) and not context.links.IsConnected(clientId):
        await asyncio.sleep(WAKE_POLL_SECONDS)
    if not context.links.IsConnected(clientId):
        raise HTTPException(504, "client did not come online after WoL (try the relay)")


async def Dispatch(context: ServerContext, clientId: str, action: str, data: dict,
                   timeout: float = DEFAULT_TIMEOUT, wake: bool = False,
                   wakeTimeout: float = DEFAULT_WAKE_TIMEOUT) -> dict:
    """{ok: true, woke, result: <the agent's reply>}."""
    order = _Order(action, data)
    if order["order"] in ("run", "runQueue"):
        order["timeouts"] = {"launchTimeout": context.config.launchTimeout,
                             "stallTimeout": context.config.stallTimeout}
        # Settings > Debug: proves the dispatch and status relay without touching a real game; the agent swaps in
        # its dummy automaton for whatever was asked
        if context.config.debugDummyMode:
            order["dummy"] = True
    woke = False
    if wake and not context.links.IsConnected(clientId):
        await _WakeAndWait(context, clientId, action, wakeTimeout)
        woke = True
    try:
        result = await context.links.Order(clientId, order, timeout)
    except ClientOffline:
        raise HTTPException(409, "client not connected") from None
    except TimeoutError:
        raise HTTPException(504, "client did not respond in time") from None
    if (order["order"] == "settings") and (order["request"].get("op") == "write"):
        RecordWrite(context.dataDir, clientId, order["automaton"], order["request"], result)
    return {"ok": True, "woke": woke, "result": result}

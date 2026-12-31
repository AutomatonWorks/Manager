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

from automaton_manager.agent.runs.RunSteps import FINISH_ACTIONS
from automaton_manager.server.clients.AgentLinks import ClientOffline
from automaton_manager.server.clients.WakeOnLan import WakeClient
from automaton_manager.server.ServerContext import ServerContext
from automaton_manager.server.SettingsAudit import RecordWrite
from automaton_manager.shared import RunAccount, StagePick, WireProtocol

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


def _Pick(data: dict) -> dict:
    try:
        return StagePick.Check(data["pick"])
    except StagePick.BadPick as error:
        raise HTTPException(422, str(error)) from error


def _RunStep(raw: object) -> dict:
    """A dashboard step ({automaton, mode} or {automaton, macro, pick?}) as the agent's run step."""
    if not isinstance(raw, dict):
        raise HTTPException(422, "a run step is not an object")
    step = {"automaton": _Text(raw, "automaton"), "onFinish": _Finish(raw)}
    if "mode" in raw:
        if "pick" in raw:
            raise HTTPException(422, "only a macro takes a pick")
        step.update({"kind": "launch", "target": _Text(raw, "mode")})
        if isinstance(raw.get("preset"), dict):
            step["preset"] = raw["preset"]
    else:
        step.update({"kind": "macro", "target": _Text(raw, "macro")})
        if "pick" in raw:
            step["pick"] = _Pick(raw)
    try:
        account = RunAccount.Target(raw, step["kind"] == "launch")
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    if account is not None:
        # Older agents reject unknown kinds instead of dropping the account and running on the wrong slot.
        step.update(kind="accountLaunch", account=account)
    if raw.get("ignoreLocks") is True:
        step["ignoreLocks"] = True
    if raw.get("waitForUser") is True:
        if (step["kind"] == "macro") or (step["onFinish"] != "none"):
            raise HTTPException(422, "Wait for user needs a launch step with no other end action")
        # Older agents reject an unknown finish action instead of silently switching accounts.
        step["onFinish"] = "wait"
    return step


def _RunOrder(data: dict) -> dict:
    steps = data.get("steps")
    if (not isinstance(steps, list)) or (not steps):
        raise HTTPException(422, "steps is missing")
    ordered = [_RunStep(raw) for raw in steps]
    if ordered[-1]["onFinish"] == "wait":
        raise HTTPException(422, "Wait for user needs a following step")
    order = {"order": "run", "steps": ordered, "runId": uuid.uuid4().hex[:16]}
    if data.get("retry") is True:
        order["retry"] = True
    elif data.get("scheduleName"):
        order["scheduleName"] = _Text(data, "scheduleName")
    return order


def _Order(action: str, data: dict) -> dict:
    if action == "run":
        return _RunOrder(data)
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
    if action == "self_update":
        return {"order": "selfUpdate"}
    if action == "power":
        return _PowerOrder(data)
    raise HTTPException(422, f"unknown action {action}")


def _PowerOrder(data: dict) -> dict:
    power = data.get("action")
    if power not in WireProtocol.POWER_ACTIONS:
        raise HTTPException(422, f"action must be one of {', '.join(WireProtocol.POWER_ACTIONS)}")
    return {"order": "power", "action": power}


def _GameAudioOrder(data: dict) -> dict:
    # no automaton: the game in front, the one the player shows
    automaton = data.get("automaton", "")
    if not isinstance(automaton, str):
        raise HTTPException(422, "automaton is not text")
    order = {"order": "gameAudio", "automaton": automaton}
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
    if order["order"] == "run":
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

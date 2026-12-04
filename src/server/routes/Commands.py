"""POST /api/clients/{clientId}/command: the dashboard's orders for one PC, the same route and reply shape as Ultra.

  {"action": "run", "data": {"automaton": <app>, "mode": <key>, "onFinish": ...}
                            | {"automaton": <app>, "macro": <id>, "pick": {...}, "onFinish": ...}}
  pick (macros only, optional): a flat object of up to 8 named whole numbers, ZZZ: typeId, stageId, amount, espresso
  onFinish (optional, "none" when absent): none | minimize | close | sleep, what happens to the game afterwards
  {"action": "run_queue", "data": {"queue": [{"automaton": <app>, "mode": <key>, "onFinish": ..., "preset"?: ...}]}}
  {"action": "stop"}                                    halts the run at the step it is on
  {"action": "close_game", "data": {"automaton": <app>}}
  {"action": "start_automaton", "data": {"automaton": <app>}}   beside its game, opened without it
  {"action": "settings", "data": {"automaton": <app>, "request": {"op": ..., ...}}}
  {"action": "refresh"}
  {"action": "get_log"}                                 the client's run log so far (the Log button)
-> {"ok": true, "result": <the agent's reply>}; 409 when the PC is not connected, 504 when it never answers.
Modes and macros go by key, never by number or position; a queue holds launch modes only. Every settings write is
logged on the manager too.
"""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from automaton_manager.agent.RunSteps import FINISH_ACTIONS
from automaton_manager.server import ServerContext
from automaton_manager.server.AgentLinks import ClientOffline
from automaton_manager.server.SettingsAudit import RecordWrite
from automaton_manager.shared import StagePick

log = logging.getLogger("automaton_manager.server")
router = APIRouter()


class CommandRequest(BaseModel):
    action: str
    data: dict = {}
    timeout: float = 30.0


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


def _RunOrder(data: dict) -> dict:
    automaton = _Text(data, "automaton")
    runId = uuid.uuid4().hex[:16]
    if "mode" in data:
        if "pick" in data:
            raise HTTPException(422, "only a macro takes a pick")
        return {"order": "run", "automaton": automaton, "kind": "launch", "target": _Text(data, "mode"),
                "runId": runId, "onFinish": _Finish(data)}
    order = {"order": "run", "automaton": automaton, "kind": "macro", "target": _Text(data, "macro"), "runId": runId,
             "onFinish": _Finish(data)}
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
        steps.append(step)
    return {"order": "runQueue", "queue": steps, "runId": uuid.uuid4().hex[:16]}


def _Order(body: CommandRequest) -> dict:
    data = body.data
    if body.action == "run":
        return _RunOrder(data)
    if body.action == "run_queue":
        return _QueueOrder(data)
    if body.action == "stop":
        return {"order": "stop"}
    if body.action == "close_game":
        return {"order": "closeGame", "automaton": _Text(data, "automaton")}
    if body.action == "start_automaton":
        return {"order": "startAutomaton", "automaton": _Text(data, "automaton")}
    if body.action == "settings":
        request = data.get("request")
        if not isinstance(request, dict):
            raise HTTPException(422, "request is missing")
        return {"order": "settings", "automaton": _Text(data, "automaton"), "request": request}
    if body.action == "refresh":
        return {"order": "refresh"}
    if body.action == "get_log":
        return {"order": "getLog"}
    raise HTTPException(422, f"unknown action {body.action}")


@router.post("/api/clients/{clientId}/command")
async def Command(clientId: str, body: CommandRequest, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    order = _Order(body)
    if (order["order"] in ("run", "runQueue")) and context.config.debugDummyMode:
        # Settings > Debug: proves the dispatch and status relay without touching a real game; the agent swaps in
        # its dummy automaton for whatever was asked
        order["dummy"] = True
    try:
        result = await context.links.Order(clientId, order, body.timeout)
    except ClientOffline:
        raise HTTPException(409, "client not connected") from None
    except TimeoutError:
        raise HTTPException(504, "client did not respond in time") from None
    if (order["order"] == "settings") and (order["request"].get("op") == "write"):
        RecordWrite(context.dataDir, clientId, order["automaton"], order["request"], result)
    return {"ok": True, "result": result}

"""POST /api/clients/{clientId}/command: the dashboard's orders for one PC, the same route and reply shape as Ultra.

  {"action": "run", "data": {"automaton": <app>, "mode": <key>} | {"automaton": <app>, "macro": <id>, "pick": {...}}}
  pick (macros only, optional): a flat object of up to 8 named whole numbers, ZZZ: typeId, stageId, amount, espresso
  {"action": "settings", "data": {"automaton": <app>, "request": {"op": ..., ...}}}
  {"action": "refresh"}
-> {"ok": true, "result": <the agent's reply>}; 409 when the PC is not connected, 504 when it never answers.
Modes and macros go by key, never by number or position. Every settings write is logged on the manager too.
"""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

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


def _RunOrder(data: dict) -> dict:
    automaton = _Text(data, "automaton")
    runId = uuid.uuid4().hex[:16]
    if "mode" in data:
        if "pick" in data:
            raise HTTPException(422, "only a macro takes a pick")
        return {"order": "run", "automaton": automaton, "kind": "launch", "target": _Text(data, "mode"),
                "runId": runId}
    order = {"order": "run", "automaton": automaton, "kind": "macro", "target": _Text(data, "macro"), "runId": runId}
    if "pick" in data:
        try:
            order["pick"] = StagePick.Check(data["pick"])
        except StagePick.BadPick as error:
            raise HTTPException(422, str(error)) from error
    return order


def _Order(body: CommandRequest) -> dict:
    data = body.data
    if body.action == "run":
        return _RunOrder(data)
    if body.action == "settings":
        request = data.get("request")
        if not isinstance(request, dict):
            raise HTTPException(422, "request is missing")
        return {"order": "settings", "automaton": _Text(data, "automaton"), "request": request}
    if body.action == "refresh":
        return {"order": "refresh"}
    raise HTTPException(422, f"unknown action {body.action}")


@router.post("/api/clients/{clientId}/command")
async def Command(clientId: str, body: CommandRequest, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    order = _Order(body)
    if (order["order"] == "run") and context.config.debugDummyMode:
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

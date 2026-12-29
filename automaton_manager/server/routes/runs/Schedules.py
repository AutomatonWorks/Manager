"""The stored daily schedules (Ultra's routes/schedules.py). Firing them is schedules.Scheduler's job.

  GET    /api/schedules         -> {schedules: [...], now}; now: the manager's local time, which "at" is in
  POST   /api/schedules         ScheduleBody -> {ok, schedule}
  PATCH  /api/schedules/{id}    ScheduleUpdate -> {ok, schedule}; only the fields given change
  DELETE /api/schedules/{id}    -> {ok}

The client only has to be known, not connected: a schedule may target a PC that is off and gets woken. A macro is
refused: it drives an already-open game, which a schedule firing at a just-woken PC cannot promise.
"""

from __future__ import annotations

import logging
import secrets
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from automaton_manager.schedules import ScheduleStore
from automaton_manager.server import ServerContext
from automaton_manager.shared import RunAccount

ID_BYTES = 4

log = logging.getLogger("automaton_manager.server")
router = APIRouter()


class ScheduleBody(BaseModel):
    clientId: str
    # the dashboard's run steps (routes.Commands), launch modes only
    steps: list[dict]
    # "HH:MM" 24h, the manager's local time
    at: str
    # weekday numbers, 0 = Monday; [] = every day
    days: list[int] = []
    # Wake-on-LAN the client first when it is offline
    wake: bool = True


class ScheduleUpdate(BaseModel):
    enabled: bool | None = None
    at: str | None = None
    days: list[int] | None = None
    wake: bool | None = None


def _CheckedAt(value: object) -> str:
    at = ScheduleStore.NormalizeAt(value)
    if at is None:
        raise HTTPException(422, f"'{value}' isn't a time of day - use HH:MM (24h)")
    return at


def _CheckedDays(days: object) -> list[int]:
    if not ScheduleStore.ValidDays(days):
        raise HTTPException(422, "days must be weekday numbers, 0 (Mon) to 6 (Sun)")
    return days


@router.get("/api/schedules")
def ListSchedules(request: Request) -> dict:
    return {"schedules": ScheduleStore.Load(ServerContext.FromRequest(request).dataDir),
            "now": datetime.now().isoformat(timespec="seconds")}


@router.post("/api/schedules")
def AddSchedule(body: ScheduleBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    if body.clientId not in {client["clientId"] for client in context.registry.List()}:
        raise HTTPException(422, f"unknown client '{body.clientId}'")
    if not body.steps:
        raise HTTPException(422, "a schedule needs at least one step")
    try:
        for step in body.steps:
            RunAccount.Target(step, "mode" in step)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    macros = ScheduleStore.MacroModes(body.steps)
    if macros:
        raise HTTPException(400, f"{', '.join(macros)} needs the game already open, so it can only be run now - "
                                 "not scheduled")
    schedule = {"id": secrets.token_hex(ID_BYTES), "clientId": body.clientId, "steps": body.steps,
                "at": _CheckedAt(body.at), "days": _CheckedDays(body.days), "wake": body.wake, "enabled": True}
    with ScheduleStore.LOCK:
        schedules = ScheduleStore.Load(context.dataDir)
        schedules.append(schedule)
        ScheduleStore.Save(context.dataDir, schedules)
    log.info("schedule added: %s, %d step(s) on %s at %s", schedule["id"], len(schedule["steps"]),
             schedule["clientId"], schedule["at"])
    return {"ok": True, "schedule": schedule}


@router.patch("/api/schedules/{scheduleId}")
def UpdateSchedule(scheduleId: str, body: ScheduleUpdate, request: Request) -> dict:
    dataDir = ServerContext.FromRequest(request).dataDir
    if body.at is not None:
        body.at = _CheckedAt(body.at)
    if body.days is not None:
        _CheckedDays(body.days)
    with ScheduleStore.LOCK:
        schedules = ScheduleStore.Load(dataDir)
        for schedule in schedules:
            if isinstance(schedule, dict) and (str(schedule.get("id")) == scheduleId):
                for field in ("enabled", "at", "days", "wake"):
                    value = getattr(body, field)
                    if value is not None:
                        schedule[field] = value
                ScheduleStore.Save(dataDir, schedules)
                return {"ok": True, "schedule": schedule}
    raise HTTPException(404, "no such schedule")


@router.delete("/api/schedules/{scheduleId}")
def DeleteSchedule(scheduleId: str, request: Request) -> dict:
    dataDir = ServerContext.FromRequest(request).dataDir
    with ScheduleStore.LOCK:
        schedules = ScheduleStore.Load(dataDir)
        kept = [schedule for schedule in schedules
                if not (isinstance(schedule, dict) and (str(schedule.get("id")) == scheduleId))]
        if len(kept) == len(schedules):
            raise HTTPException(404, "no such schedule")
        ScheduleStore.Save(dataDir, kept)
    return {"ok": True}

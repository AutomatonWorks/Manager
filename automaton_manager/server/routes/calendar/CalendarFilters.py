"""The calendar's source switches, filter rules and "Mark as duplicate" links (eventcalendar.SourceSwitches, CalendarRules,
ManualLinks). Responses are camelCase like the other calendar routes.

  GET    /api/calendar/sources                    -> {sources: {ennead | automatonworks: {enabled, shown, okAt,
                                                     errors: [{game, error}]}}}: one switch per source for every
                                                     game; okAt is the latest successful fetch of any game (null if
                                                     none), errors the games whose last fetch failed
  PUT    /api/calendar/sources/{source}           {enabled} -> the same
  POST   /api/calendar/sources/clear              {game} -> {removed, sources}: deletes the game's Ennead and
                                                     AutomatonWorks API items (never the user's) and fetches both again
                                                     (eventcalendar.SourceReset)
  GET    /api/calendar/rules                      -> {rules: [rule]}
  POST   /api/calendar/rules                      RuleBody -> {rule, created}
  PUT    /api/calendar/rules/{ruleId}             RuleBody -> {rule}
  DELETE /api/calendar/rules/{ruleId}             -> {ok}
  POST   /api/calendar/links                      {key, otherKey} -> {linked}: false when they already were
  DELETE /api/calendar/links                      {key} -> {ok}: unlinks the pair the item is in

A rule is {id, game, source, category, match, text, action}; see CalendarRules for what each field takes.
"""

from __future__ import annotations

import logging
import secrets
from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.items import ItemEdits, ManualLinks
from automaton_manager.eventcalendar.timing import CalendarRules
from automaton_manager.server import ServerContext
from automaton_manager.server.routes.calendar.Calendar import Camel

log = logging.getLogger("automaton_manager.server")

router = APIRouter()

SourceName = Literal["ennead", "automatonworks"]


class SourceBody(BaseModel):
    enabled: bool


class ClearBody(BaseModel):
    game: Literal["genshin", "zzz", "hsr"]


class RuleBody(BaseModel):
    # chosen by the client so a retried create does not add a second rule
    id: str | None = Field(default=None, min_length=1, max_length=64)
    game: Literal["any", "genshin", "zzz", "hsr"]
    source: Literal["any", "ennead", "automatonworks", "user"]
    category: Literal["any", "notice", "challenge", "event", "reminder"]
    match: Literal["contains", "regex"]
    text: str = Field(max_length=500)
    action: Literal["hide", "mute"]

    def Rule(self, ruleId: str) -> dict:
        return {**self.model_dump(), "id": ruleId}


class LinkBody(BaseModel):
    key: str
    otherKey: str


class UnlinkBody(BaseModel):
    key: str


def _Calendar(request: Request) -> CalendarService:
    return ServerContext.FromRequest(request).calendar


def _Sources(request: Request) -> dict:
    return Camel({"sources": _Calendar(request).SourceReport()})


@router.get("/api/calendar/sources")
def GetSources(request: Request) -> dict:
    return _Sources(request)


@router.post("/api/calendar/sources/clear")
def ClearSources(body: ClearBody, request: Request) -> dict:
    removed = _Calendar(request).ClearSources(body.game)
    log.info("calendar sources cleared for %s: %d item(s) deleted, fetching again", body.game, removed)
    return {"removed": removed, **_Sources(request)}


@router.put("/api/calendar/sources/{source}")
def SetSource(source: SourceName, body: SourceBody, request: Request) -> dict:
    _Calendar(request).SetSource(source, body.enabled)
    log.info("calendar source %s turned %s", source, "on" if body.enabled else "off")
    return _Sources(request)


def _EditRules[Result](request: Request, change: Callable[[dict], Result]) -> Result:
    try:
        return _Calendar(request).Edit(change)
    except CalendarRules.BadRule as error:
        raise HTTPException(422, str(error)) from error
    except CalendarRules.RuleNotFound as error:
        raise HTTPException(404, f"no filter rule {error.args[0]!r}") from error


@router.get("/api/calendar/rules")
def ListRules(request: Request) -> dict:
    with _Calendar(request).store.Transaction() as (data, _mark):
        return {"rules": list(CalendarRules.Rules(data))}


@router.post("/api/calendar/rules")
def CreateRule(body: RuleBody, request: Request) -> dict:
    rule = body.Rule(body.id or secrets.token_hex(6))
    created = _EditRules(request, lambda data: CalendarRules.AddRule(data, rule))
    if created:
        log.info("calendar filter rule added: %s %s %r", rule["action"], rule["match"], rule["text"])
    return {"rule": rule, "created": created}


@router.put("/api/calendar/rules/{ruleId}")
def EditRule(ruleId: str, body: RuleBody, request: Request) -> dict:
    if (body.id is not None) and (body.id != ruleId):
        raise HTTPException(422, "the body's id does not match the rule's")
    rule = body.Rule(ruleId)
    _EditRules(request, lambda data: CalendarRules.ReplaceRule(data, rule))
    return {"rule": rule}


@router.delete("/api/calendar/rules/{ruleId}")
def DeleteRule(ruleId: str, request: Request) -> dict:
    _EditRules(request, lambda data: CalendarRules.DeleteRule(data, ruleId))
    log.info("calendar filter rule deleted: %s", ruleId)
    return {"ok": True}


def _EditLinks[Result](request: Request, change: Callable[[dict], Result]) -> Result:
    try:
        return _Calendar(request).Edit(change)
    except ItemEdits.ItemNotFound as error:
        raise HTTPException(404, f"no calendar item or link {error.args[0]!r}") from error
    except ItemEdits.ItemRefused as error:
        raise HTTPException(409, str(error)) from error


@router.post("/api/calendar/links")
def LinkItems(body: LinkBody, request: Request) -> dict:
    linked = _EditLinks(request, lambda data: ManualLinks.Link(data, body.key, body.otherKey))
    if linked:
        log.info("calendar items linked as the same: %s = %s", body.key, body.otherKey)
    return {"linked": linked}


@router.delete("/api/calendar/links")
def UnlinkItems(body: UnlinkBody, request: Request) -> dict:
    _EditLinks(request, lambda data: ManualLinks.Unlink(data, body.key))
    log.info("calendar items unlinked: %s", body.key)
    return {"ok": True}

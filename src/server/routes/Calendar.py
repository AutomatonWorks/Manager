"""The calendar's routes. Every response is camelCase; items keep the stored item's fields (see
eventcalendar.Rendering for what a row adds).

  GET    /api/calendar                 -> {now, games: [{key, label, shortLabel, order, region,
                                            resetUtcOffsetHours, enneadFetched, awFetched, awDocument,
                                            challengeCadenceDays}], regions: [{key, label, utcOffsetHours}],
                                            categories, categoryLabels, items: {game: [row]},
                                            banners: {game: {...} | null},
                                            accounts: {game: [{id, name, nickname}]}, tracking,
                                            multiAccount}
  POST   /api/calendar/refresh         -> the same, after fetching every source now
  POST   /api/calendar/items           CreateItemBody -> {key, created}
  PUT    /api/calendar/items           EditItemBody   -> {key, changed}
  DELETE /api/calendar/items           {key, account} -> {action: "deleted" | "done"}
  POST   /api/calendar/done            DoneBody       -> {ok}
  POST   /api/calendar/snooze          SnoozeBody     -> {ok}
  PUT    /api/calendar/reminder        ReminderBody   -> {ok}
  POST   /api/calendar/revert          {key}          -> {ok}
  GET    /api/calendar/discrepancies   -> {game: {checkedAt, matched, differentDates: [{ennead, api}], onlyEnnead,
                                            onlyApi} | null}
  GET    /api/calendar/games           -> {games: [...]}
  PUT    /api/calendar/games/{game}/region  RegionBody -> {games: [...]}
  GET    /api/calendar/interval        -> {hours}: how often the sources are fetched
  PUT    /api/calendar/interval        IntervalBody -> {hours}

Every route that changes one account's state (delete of a source item, done, snooze, reminder) and a create tied to
one account take the account's id: 400 when the item's game does not track it. Rows carry their account in
"account"; the tracked accounts and the Tracking filter are in routes.CalendarTracking.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request

from automaton_manager.eventcalendar import CalendarAccounts, Games, ItemEdits
from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.ItemShape import GameOfKey
from automaton_manager.server import ServerContext
from automaton_manager.server.routes.CalendarBodies import (
    AccountBody,
    CreateItemBody,
    DoneBody,
    EditItemBody,
    GameKey,
    GameLayoutBody,
    IntervalBody,
    KeyBody,
    RegionBody,
    ReminderBody,
    SnoozeBody,
)

log = logging.getLogger("automaton_manager.server")

router = APIRouter()

SNAKE_NAME = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$")


def _CamelName(name: str) -> str:
    if not SNAKE_NAME.match(name):
        return name
    first, *rest = name.split("_")
    return first + "".join(part.capitalize() for part in rest)


def Camel(value: object) -> object:
    """The store's snake_case field names as the API's camelCase, at every depth."""
    if isinstance(value, dict):
        return {_CamelName(key) if isinstance(key, str) else key: Camel(inner) for key, inner in value.items()}
    if isinstance(value, list):
        return [Camel(inner) for inner in value]
    return value


def _Calendar(request: Request) -> CalendarService:
    return ServerContext.FromRequest(request).calendar


def _Edit[Result](request: Request, change: Callable[[dict], Result]) -> Result:
    try:
        return _Calendar(request).Edit(change)
    except ItemEdits.ItemNotFound as error:
        raise HTTPException(404, f"no calendar item {error.args[0]!r}") from error
    except ItemEdits.ItemRefused as error:
        raise HTTPException(409, str(error)) from error


def _CheckAccount(request: Request, game: str, account: str) -> None:
    try:
        _Calendar(request).Tracking().Check(game, account)
    except CalendarAccounts.AccountNotTracked as error:
        raise HTTPException(400, str(error)) from error


@router.get("/api/calendar")
def GetCalendar(request: Request) -> dict:
    return Camel(_Calendar(request).Payload())


@router.post("/api/calendar/refresh")
def RefreshCalendar(request: Request) -> dict:
    log.info("calendar refresh requested")
    _Calendar(request).Refresh(force=True)
    return Camel(_Calendar(request).Payload())


@router.post("/api/calendar/items")
def CreateItem(body: CreateItemBody, request: Request) -> dict:
    if body.forAccount is not None:
        _CheckAccount(request, body.game, body.forAccount)
    key, created = _Edit(request, lambda data: ItemEdits.CreateUserItem(data, body.game, body.Stored(), body.key,
                                                                        body.forAccount))
    if created:
        log.info("calendar item created: %s", key)
    return {"key": key, "created": created}


@router.put("/api/calendar/items")
def EditItem(body: EditItemBody, request: Request) -> dict:
    fields = body.Stored()
    if "forAccount" in body.model_fields_set:
        if body.forAccount is not None:
            _CheckAccount(request, GameOfKey(body.key), body.forAccount)
        fields["for_account"] = body.forAccount
    changed = _Edit(request, lambda data: ItemEdits.UpdateItem(data, body.key, fields))
    return {"key": body.key, "changed": changed}


@router.delete("/api/calendar/items")
def DeleteItem(body: AccountBody, request: Request) -> dict:
    _CheckAccount(request, GameOfKey(body.key), body.account)
    action = _Edit(request, lambda data: ItemEdits.DeleteItem(data, body.key, body.account))
    log.info("calendar item %s: %s", action, body.key)
    return {"action": action}


@router.post("/api/calendar/done")
def SetDone(body: DoneBody, request: Request) -> dict:
    if (body.doneWeek is None) != (body.doneCount is None):
        raise HTTPException(422, "doneCount and doneWeek go together")
    _CheckAccount(request, GameOfKey(body.key), body.account)
    quota = {"done_count": body.doneCount, "done_week": body.doneWeek} if (body.doneWeek is not None) else None
    _Edit(request, lambda data: ItemEdits.SetDone(data, body.key, body.account, body.done, body.occurrence, quota))
    return {"ok": True}


@router.post("/api/calendar/snooze")
def Snooze(body: SnoozeBody, request: Request) -> dict:
    """Its own route rather than a field of the edit: an edit pins the item, and a pinned source item stops taking
    its source's corrections."""
    _CheckAccount(request, GameOfKey(body.key), body.account)
    _Edit(request, lambda data: ItemEdits.SetSnooze(data, body.key, body.account, body.until))
    return {"ok": True}


@router.put("/api/calendar/reminder")
def SetReminder(body: ReminderBody, request: Request) -> dict:
    _CheckAccount(request, GameOfKey(body.key), body.account)
    now = _Calendar(request).Now()
    _Edit(request, lambda data: ItemEdits.SetReminder(data, body.key, body.account, body.days, now))
    return {"ok": True}


@router.post("/api/calendar/revert")
def Revert(body: KeyBody, request: Request) -> dict:
    _Edit(request, lambda data: ItemEdits.RevertItem(data, body.key))
    log.info("calendar item reverted to its source: %s", body.key)
    return {"ok": True}


@router.get("/api/calendar/discrepancies")
def Discrepancies(request: Request) -> dict:
    return Camel(_Calendar(request).Discrepancies())


@router.get("/api/calendar/games")
def ListGames(request: Request) -> dict:
    return Camel({"games": _Calendar(request).GameList()})


@router.put("/api/calendar/games/{game}/region")
def SetRegion(game: GameKey, body: RegionBody, request: Request) -> dict:
    _Calendar(request).SetRegion(game, body.region)
    log.info("%s server region set to %s", game, body.region)
    return Camel({"games": _Calendar(request).GameList()})


@router.put("/api/calendar/games")
def SetGameLayout(body: GameLayoutBody, request: Request) -> dict:
    """The Settings Games tab: every game's order and enabled flag at once."""
    try:
        _Calendar(request).SetGameLayout([(entry.key, entry.enabled) for entry in body.games])
    except Games.BadGameSettings as error:
        raise HTTPException(422, str(error)) from error
    log.info("games set to %s", ", ".join(f"{entry.key}{'' if entry.enabled else ' (off)'}" for entry in body.games))
    return Camel({"games": _Calendar(request).GameList()})


@router.get("/api/calendar/interval")
def GetInterval(request: Request) -> dict:
    return {"hours": ServerContext.FromRequest(request).config.calendarPollHours}


@router.put("/api/calendar/interval")
def SetInterval(body: IntervalBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    context.config.calendarPollHours = body.hours
    context.config.Save(context.dataDir)
    log.info("calendar refresh interval set to %sh", body.hours)
    return {"hours": body.hours}

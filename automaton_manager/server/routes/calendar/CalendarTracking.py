"""Events & Reminders accounts: which HoYoLAB accounts each game's card tracks (Manage) and the Tracking filter
(eventcalendar.CalendarAccounts).

  GET /api/calendar/accounts  -> {games: [{key, label, accounts: [{id, name, nickname, level, open, tracked}]}],
                                  tracking} for the games shown on the dashboard, in its order, each with every
                                  account a client allows for it; nickname and level are null until known, open counts
                                  what the account's section of the card shows
  PUT /api/calendar/accounts  {game, account, tracked} -> the same; 404 for an account no client allows for the game
  PUT /api/calendar/accounts/order  {game, accounts: [id]} -> the same; the game's accounts in their new order (Manage's
                                  arrows), 422 unless it lists each of them once
  PUT /api/calendar/tracking  {account} -> {tracking}; "" is every account, 404 for an account no game tracks
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from automaton_manager.eventcalendar.accounts import CalendarAccounts
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.hoyolab import NotesFetch
from automaton_manager.server import ServerContext
from automaton_manager.server.routes.calendar.CalendarBodies import GameKey

log = logging.getLogger("automaton_manager.calendar")
router = APIRouter()


class TrackedBody(BaseModel):
    game: GameKey
    account: str
    tracked: bool


class OrderBody(BaseModel):
    game: GameKey
    accounts: list[str]


class TrackingBody(BaseModel):
    account: str


def _Accounts(context: ServerContext.ServerContext) -> dict:
    tracking = context.calendar.Tracking()
    openCounts = context.calendar.OpenCounts()
    recordCards = NotesFetch.CachedRecordCards(context.dataDir)
    games = []
    for game in Games.VisibleGames(context.config.games):
        tracked = set(tracking.TrackedIds(game))
        rows = []
        for account in tracking.allowed.get(game) or []:
            card = recordCards.get(account.cardKey, {})
            rows.append({"id": account.id, "name": account.name, "nickname": account.nickname or card.get("nickname"),
                         "level": card.get("level"), "open": openCounts[game].get(account.id, 0),
                         "tracked": account.id in tracked})
        games.append({"key": game, "label": context.config.games[game]["label"], "accounts": rows})
    return {"games": games, "tracking": tracking.filter}


@router.get("/api/calendar/accounts")
def GetAccounts(request: Request) -> dict:
    return _Accounts(ServerContext.FromRequest(request))


@router.put("/api/calendar/accounts")
def SetTracked(body: TrackedBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    try:
        choices = CalendarAccounts.SetTracked(context.calendar.Tracking(), context.config.calendarAccounts, body.game,
                                              body.account, body.tracked)
    except CalendarAccounts.AccountNotTracked as error:
        raise HTTPException(404, str(error)) from error
    context.config.calendarAccounts = choices
    context.config.Save(context.dataDir)
    log.info("%s calendar account %s %s", body.game, body.account, "tracked" if body.tracked else "not tracked")
    return _Accounts(context)


@router.put("/api/calendar/accounts/order")
def SetAccountOrder(body: OrderBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    try:
        order = CalendarAccounts.Reordered(context.calendar.Tracking(), body.game, body.accounts)
    except CalendarAccounts.AccountNotTracked as error:
        raise HTTPException(422, str(error)) from error
    context.config.calendarAccountOrder = {**context.config.calendarAccountOrder, body.game: order}
    context.config.Save(context.dataDir)
    return _Accounts(context)


@router.put("/api/calendar/tracking")
def SetTracking(body: TrackingBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    tracking = context.calendar.Tracking()
    known = {account for game in Games.GAME_KEYS for account in tracking.TrackedIds(game)}
    known.discard(CalendarAccounts.ANONYMOUS)
    special = (CalendarAccounts.ALL_ACCOUNTS, CalendarAccounts.NO_ACCOUNTS)
    if (body.account not in special) and not set(body.account.split(",")).issubset(known):
        raise HTTPException(404, f"no game tracks account {body.account!r}")
    context.config.calendarTracking = body.account
    context.config.Save(context.dataDir)
    return {"tracking": body.account}

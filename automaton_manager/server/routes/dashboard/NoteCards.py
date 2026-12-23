"""Game notes > Manage > Games & accounts: which (account, game) note cards show and which notify (hoyolab.NoteCards).

  GET /api/note_cards  -> {games: [{key, label, cards: [{key, account, accountName, nickname, level, uid, shown,
                          notify}]}], order: [cardKey]} for the games shown on the dashboard, in its order, each game's cards in
                          the order the notes show them (hidden ones too, where they would show); order is that order
                          for every card, what Manage's arrows send back to /api/notes_order; nickname and level are
                          null until known
  PUT /api/note_cards  {key, shown?, notify?} -> {ok, cards: {cardKey: shown}, notify: {cardKey: notify}}; one left
                          out keeps its value; 404 for a card no client allows
  PUT /api/notes_order {keys: [cardKey]} -> {ok, order}: the order the cards were dragged into (GET /api/notes)
A card that neither shows nor notifies is left out of the next poll cycle; the browser asks for one after a change.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from automaton_manager.eventcalendar.sources import Games
from automaton_manager.hoyolab import NotesFetch
from automaton_manager.hoyolab.NoteCards import AllowedPairs, IsNotified, IsShown, NotePair, OrderCards
from automaton_manager.server import ServerContext

log = logging.getLogger("automaton_manager.notes")
router = APIRouter()


class CardBody(BaseModel):
    key: str
    shown: bool | None = None
    notify: bool | None = None


class OrderBody(BaseModel):
    keys: list[str]


def _CardOrder(context: ServerContext.ServerContext, pairs: list[NotePair]) -> list[str]:
    """Every card key as GET /api/notes orders its cards: dashboard game order, then the order they were dragged into."""
    games = Games.OrderedGames(context.config.games)
    base = [pair.key for game in games for pair in pairs if pair.game == game]
    return [card["key"] for card in OrderCards([{"key": key} for key in base], context.config.notesOrder)]


def _Row(pair: NotePair, shown: bool, notify: bool, recordCard: dict) -> dict:
    return {"key": pair.key, "account": pair.accountId, "accountName": pair.accountName,
            "nickname": pair.nickname or recordCard.get("nickname"), "level": recordCard.get("level"),
            "uid": pair.uid, "shown": shown, "notify": notify}


@router.get("/api/note_cards")
def GetNoteCards(request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    pairs = AllowedPairs(context.notes.accounts.Load())
    shown = IsShown(pairs, context.config.notesCards)
    notified = IsNotified(pairs, context.config.notesCards, context.config.notesNotify)
    recordCards = NotesFetch.CachedRecordCards(context.dataDir)
    labels = context.notes.Labels()
    order = _CardOrder(context, pairs)
    byKey = {pair.key: pair for pair in pairs}
    games = []
    for game in Games.VisibleGames(context.config.games):
        rows = [_Row(byKey[key], shown[key], notified[key], recordCards.get(key, {})) for key in order
                if byKey[key].game == game]
        if rows:
            games.append({"key": game, "label": labels.get(game, game), "cards": rows})
    return {"games": games, "order": order}


@router.put("/api/note_cards")
def SetNoteCard(body: CardBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    config = context.config
    notified = IsNotified(AllowedPairs(context.notes.accounts.Load()), config.notesCards, config.notesNotify)
    if body.key not in notified:
        raise HTTPException(404, "no account allows this card")
    # stored on every change: showing or hiding the card must not move a notify that only followed it
    notify = notified[body.key] if (body.notify is None) else body.notify
    config.notesNotify = {**config.notesNotify, body.key: notify}
    if body.shown is not None:
        config.notesCards = {**config.notesCards, body.key: body.shown}
    config.Save(context.dataDir)
    log.info("note card %s: shown %s, notify %s", body.key, "kept" if (body.shown is None) else body.shown, notify)
    return {"ok": True, "cards": config.notesCards, "notify": config.notesNotify}


@router.put("/api/notes_order")
def SetNotesOrder(body: OrderBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    context.config.notesOrder = list(dict.fromkeys(body.keys))
    context.config.Save(context.dataDir)
    return {"ok": True, "order": context.config.notesOrder}

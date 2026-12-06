"""Game notes > Manage > Cards: which (account, game) note cards show (hoyolab.NoteCards).

  GET /api/note_cards  -> {games: [{key, label, cards: [{key, account, accountName, nickname, level, uid, shown}]}]}
                          for the games shown on the dashboard, in its order; nickname and level are null until known
  PUT /api/note_cards  {key, shown} -> {ok, cards: {cardKey: shown}}; 404 for a card no client allows
  PUT /api/notes_order {keys: [cardKey]} -> {ok, order}: the order the cards were dragged into (GET /api/notes)
A hidden card is left out of the next poll cycle; the browser asks for one after a change.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from automaton_manager.eventcalendar import Games
from automaton_manager.hoyolab import NotesFetch
from automaton_manager.hoyolab.NoteCards import AllowedPairs, IsShown, NotePair
from automaton_manager.server import ServerContext

log = logging.getLogger("automaton_manager.notes")
router = APIRouter()


class CardBody(BaseModel):
    key: str
    shown: bool


class OrderBody(BaseModel):
    keys: list[str]


def _Row(pair: NotePair, shown: bool, recordCard: dict) -> dict:
    return {"key": pair.key, "account": pair.accountId, "accountName": pair.accountName,
            "nickname": pair.nickname or recordCard.get("nickname"), "level": recordCard.get("level"),
            "uid": pair.uid, "shown": shown}


@router.get("/api/note_cards")
def GetNoteCards(request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    pairs = AllowedPairs(context.notes.accounts.Load())
    shown = IsShown(pairs, context.config.notesCards)
    recordCards = NotesFetch.CachedRecordCards(context.dataDir)
    labels = context.notes.Labels()
    games = []
    for game in Games.VisibleGames(context.config.games):
        rows = [_Row(pair, shown[pair.key], recordCards.get(pair.key, {})) for pair in pairs if pair.game == game]
        if rows:
            games.append({"key": game, "label": labels.get(game, game), "cards": rows})
    return {"games": games}


@router.put("/api/note_cards")
def SetNoteCard(body: CardBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    if body.key not in {pair.key for pair in AllowedPairs(context.notes.accounts.Load())}:
        raise HTTPException(404, "no account allows this card")
    context.config.notesCards = {**context.config.notesCards, body.key: body.shown}
    context.config.Save(context.dataDir)
    log.info("note card %s %s", body.key, "shown" if body.shown else "hidden")
    return {"ok": True, "cards": context.config.notesCards}


@router.put("/api/notes_order")
def SetNotesOrder(body: OrderBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    context.config.notesOrder = list(dict.fromkeys(body.keys))
    context.config.Save(context.dataDir)
    return {"ok": True, "order": context.config.notesOrder}

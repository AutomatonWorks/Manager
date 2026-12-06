"""The HoYoLAB notes pane and its settings, with Ultra's routes and payloads (manager/routes/notes.py):

  GET  /api/notes              -> {cards: [{key, game, label, account, accountName, header, error,
                                   lines: [{text, level}], stale?}], accounts, updated, age_seconds, last_error};
                                   one card per shown (account, game) pair (routes.NoteCards), hidden lines left out
  GET  /api/hidden_lines       -> {labels: {game: [label]}, hidden: {game: [label]}, game_labels: {game: label}}
  PUT  /api/hidden_lines       {game, label, hidden} -> {ok, hidden}
  GET  /api/muted_games        -> {muted_games: [game]}
  PUT  /api/muted_games/{game} {muted} -> {ok, muted_games}
  GET  /api/poll_interval      -> {seconds}
  PUT  /api/poll_interval      {seconds} -> {ok, seconds}; at least 30
  GET  /api/notes_columns      -> {columns}
  PUT  /api/notes_columns      {columns: 1-3} -> {columns}
  POST /api/refresh            -> {ok, cards}: a full poll cycle now; 502 when it fails
The colours use the effective alert thresholds of /api/thresholds.
"""

from __future__ import annotations

import logging
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from automaton_manager.eventcalendar import Games
from automaton_manager.hoyolab.NoteCards import OrderCards
from automaton_manager.hoyolab.NoteLevels import LineLabel
from automaton_manager.hoyolab.NoteLines import FormatLines
from automaton_manager.hoyolab.NotesPayload import FormatPayload
from automaton_manager.server import ServerContext
from automaton_manager.server.ServerConfig import MIN_POLL_SECONDS

log = logging.getLogger("automaton_manager.notes")
router = APIRouter()


class MuteBody(BaseModel):
    muted: bool


class PollIntervalBody(BaseModel):
    seconds: int


class NotesColumnsBody(BaseModel):
    columns: int = Field(ge=1, le=3)


class HiddenLineBody(BaseModel):
    game: str
    label: str
    hidden: bool


def _Save(context: ServerContext.ServerContext) -> None:
    context.config.Save(context.dataDir)


@router.get("/api/muted_games")
def GetMuted(request: Request) -> dict:
    return {"muted_games": ServerContext.FromRequest(request).config.mutedGames}


@router.put("/api/muted_games/{game}")
def SetMuted(game: str, body: MuteBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    muted = set(context.config.mutedGames)
    if body.muted:
        muted.add(game)
    else:
        muted.discard(game)
    context.config.mutedGames = sorted(muted)
    _Save(context)
    log.info("%s %s", "muted" if body.muted else "unmuted", game)
    return {"ok": True, "muted_games": context.config.mutedGames}


@router.get("/api/poll_interval")
def GetPollInterval(request: Request) -> dict:
    return {"seconds": ServerContext.FromRequest(request).config.managerPollInterval}


@router.put("/api/poll_interval")
def SetPollInterval(body: PollIntervalBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    context.config.managerPollInterval = max(MIN_POLL_SECONDS, body.seconds)
    _Save(context)
    log.info("game notes refresh interval set to %ds", context.config.managerPollInterval)
    return {"ok": True, "seconds": context.config.managerPollInterval}


@router.get("/api/notes_columns")
def GetNotesColumns(request: Request) -> dict:
    return {"columns": ServerContext.FromRequest(request).config.notesColumns}


@router.put("/api/notes_columns")
def SetNotesColumns(body: NotesColumnsBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    context.config.notesColumns = body.columns
    _Save(context)
    return {"columns": context.config.notesColumns}


@router.get("/api/notes")
def GetNotes(request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    notes = context.notes
    result, updated, error = notes.Snapshot()
    out = FormatPayload(result, Games.OrderedGames(context.config.games), notes.EffectiveThresholds(), notes.Labels())
    out["cards"] = OrderCards(out["cards"], context.config.notesOrder)
    hidden = context.config.notesHidden
    for entry in out["cards"]:
        hiddenLabels = set(hidden.get(entry["game"], []))
        if hiddenLabels:
            entry["lines"] = [line for line in entry["lines"] if LineLabel(line["text"]) not in hiddenLabels]
    out["updated"] = updated or None
    out["age_seconds"] = round(time.time() - updated, 1) if updated else None
    out["last_error"] = error or None
    return out


@router.get("/api/hidden_lines")
def GetHiddenLines(request: Request) -> dict:
    """Every known line label per game, from the unfiltered result (each game's first good card), and which are
    hidden. Lines are hidden per game, on every account's card."""
    context = ServerContext.FromRequest(request)
    result, _updated, _error = context.notes.Snapshot()
    labels: dict[str, list[str]] = {}
    pairs = result.get("pairs", {})
    for key, note in result.get("notes", {}).items():
        game = pairs[key]["game"]
        if ("error" in note) or (game in labels):
            continue
        lines = FormatLines(game, note["data"], pairs[key]["uid"])
        labels[game] = [LineLabel(text) for text, _level in lines]
    gameLabels = context.notes.Labels()
    return {"labels": labels, "hidden": context.config.notesHidden,
            "game_labels": {game: gameLabels.get(game, game) for game in labels}}


@router.put("/api/hidden_lines")
def SetHiddenLine(body: HiddenLineBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    hidden = {game: list(labels) for game, labels in context.config.notesHidden.items()}
    current = set(hidden.get(body.game, []))
    if body.hidden:
        current.add(body.label)
    else:
        current.discard(body.label)
    if current:
        hidden[body.game] = sorted(current)
    else:
        hidden.pop(body.game, None)
    context.config.notesHidden = hidden
    _Save(context)
    return {"ok": True, "hidden": hidden}


@router.post("/api/refresh")
def Refresh(request: Request) -> dict:
    """A full poll cycle now (the dashboard's Refresh button)."""
    notes = ServerContext.FromRequest(request).notes
    try:
        result = notes.RefreshOnce()
    except Exception as error:
        notes.SetError(f"{type(error).__name__}: {error}")
        raise HTTPException(502, f"refresh failed: {error}") from error
    # the raw result: its cards are keyed under "notes"
    return {"ok": True, "cards": len(result.get("notes", {}))}

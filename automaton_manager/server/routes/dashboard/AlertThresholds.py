"""Settings > Alert thresholds: every game's traffic-light thresholds, the defaults with the user's overrides on top."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from automaton_manager.alerts import Thresholds
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.server import ServerContext

log = logging.getLogger("automaton_manager.server")

router = APIRouter()


class ThresholdsBody(BaseModel):
    # {game: {line: {field: value}}}, in stored units (hours, percent)
    thresholds: dict


def _Table(request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    games = Games.VisibleGames(context.config.games)
    return {
        "games": games,
        "thresholds": Thresholds.Effective(context.config.thresholds),
        "fields": {game: [{"line": line, "label": label} for line, label in Thresholds.THRESHOLD_FIELDS[game]]
                   for game in games},
    }


@router.get("/api/thresholds")
def GetThresholds(request: Request) -> dict:
    return _Table(request)


@router.put("/api/thresholds")
def SetThresholds(body: ThresholdsBody, request: Request) -> dict:
    try:
        overrides = Thresholds.Overrides(body.thresholds)
    except Thresholds.BadThresholds as error:
        raise HTTPException(422, str(error)) from error
    context = ServerContext.FromRequest(request)
    # in place: the calendar holds this same dict
    context.config.thresholds.clear()
    context.config.thresholds.update(overrides)
    context.config.Save(context.dataDir)
    log.info("alert thresholds saved (%d game(s) differ from the defaults)", len(overrides))
    return _Table(request)

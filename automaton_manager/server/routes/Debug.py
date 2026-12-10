"""Settings > Debug: raw upstream JSON for troubleshooting, without the manager's own parsing or storing, and the
dummy-automaton toggle (Ultra's manager/routes/debug.py).

  GET /api/debug/ennead_export         -> {game: Ennead's raw calendar payload | {error}} for the visible games
  GET /api/debug/automatonworks_export -> {game: the AutomatonWorks API's raw calendar JSON | {error}}, same games
  GET /api/debug/hoyo_export           -> {cardKey: HoYoLAB's raw {retcode, message, data} | {error}} for the polled
                                       note cards ("game:uid")
  GET /api/debug/dummy_mode            -> {enabled}
  PUT /api/debug/dummy_mode            {enabled} -> {enabled}; while on, run orders carry "dummy": true
                                       (routes.Commands)
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from pydantic import BaseModel

from automaton_manager.server import ServerContext

log = logging.getLogger("automaton_manager.server")
router = APIRouter()


class DummyModeBody(BaseModel):
    enabled: bool


@router.get("/api/debug/ennead_export")
def EnneadExport(request: Request) -> dict:
    return ServerContext.FromRequest(request).calendar.RawEnnead()


@router.get("/api/debug/automatonworks_export")
def AutomatonWorksExport(request: Request) -> dict:
    return ServerContext.FromRequest(request).calendar.RawAutomatonWorks()


@router.get("/api/debug/hoyo_export")
def HoyoExport(request: Request) -> dict:
    return ServerContext.FromRequest(request).notes.RawExport()


@router.get("/api/debug/dummy_mode")
def GetDummyMode(request: Request) -> dict:
    return {"enabled": ServerContext.FromRequest(request).config.debugDummyMode}


@router.put("/api/debug/dummy_mode")
def SetDummyMode(body: DummyModeBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    context.config.debugDummyMode = body.enabled
    context.config.Save(context.dataDir)
    log.info("debug dummy mode %s", "enabled" if body.enabled else "disabled")
    return {"enabled": context.config.debugDummyMode}

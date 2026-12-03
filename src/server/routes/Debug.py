"""Settings > Debug: raw upstream JSON for troubleshooting, without the manager's own parsing or storing.

  GET /api/debug/ennead_export -> {game: Ennead's raw calendar payload | {error}} for the visible games
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from automaton_manager.server import ServerContext

router = APIRouter()


@router.get("/api/debug/ennead_export")
def EnneadExport(request: Request) -> dict:
    return ServerContext.FromRequest(request).calendar.RawEnnead()

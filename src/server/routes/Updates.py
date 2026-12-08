"""The server's own update, for the web UI's update card (updates.ServerUpdates).

  GET /api/update   -> {current, latest: str | null, available: bool, kind: "image" | "none"}
                       kind "image": a server in a container, updated by pulling the new image
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from automaton_manager.server import ServerContext

router = APIRouter()


@router.get("/api/update")
def GetUpdate(request: Request) -> dict:
    return ServerContext.FromRequest(request).updates.State()

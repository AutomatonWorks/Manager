"""The web's guided tours: which ones the logged-in user has already been through, so each shows once per user on any
device. A tour is marked seen when it is finished or skipped.

  GET /api/tours          -> {seen: [tour id]}
  PUT /api/tours/{tour}   -> the same, with that tour marked seen
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from automaton_manager.server import ServerContext
from automaton_manager.server.access.AuthGate import SESSION_COOKIE

router = APIRouter()

TOURS = ("multiAccount",)


def _User(request: Request) -> str:
    context = ServerContext.FromRequest(request)
    userId = context.sessions.UserFor(request.cookies.get(SESSION_COOKIE, ""))
    if userId is None:
        raise HTTPException(401, "not logged in")
    return userId


@router.get("/api/tours")
def GetTours(request: Request) -> dict:
    config = ServerContext.FromRequest(request).config
    return {"seen": list(config.toursSeen.get(_User(request), []))}


@router.put("/api/tours/{tour}")
def MarkSeen(tour: str, request: Request) -> dict:
    if tour not in TOURS:
        raise HTTPException(404, f"no tour {tour!r}")
    context = ServerContext.FromRequest(request)
    userId = _User(request)
    seen = context.config.toursSeen.get(userId, [])
    if tour not in seen:
        context.config.toursSeen = {**context.config.toursSeen, userId: [*seen, tour]}
        context.config.Save(context.dataDir)
    return {"seen": list(context.config.toursSeen[userId])}

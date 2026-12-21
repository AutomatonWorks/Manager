"""The updates the web UI's update card shows: the server's own (updates.ServerUpdates) and the automatons'
(updates.AutomatonUpdates).

  GET /api/update              -> {current, latest: str | null, available: bool, kind: "image" | "none"}
                                  kind "image": a server in a container, updated by pulling the new image
  GET /api/automaton-updates   -> {releases: {repo: {version, url}}}, the latest release of each repo the PCs'
                                  manifests name; the card compares it with each PC's version
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from automaton_manager.server import ServerContext

router = APIRouter()


@router.get("/api/update")
def GetUpdate(request: Request) -> dict:
    return ServerContext.FromRequest(request).updates.State()


@router.get("/api/automaton-updates")
def GetAutomatonUpdates(request: Request) -> dict:
    return {"releases": ServerContext.FromRequest(request).automatonUpdates.Releases()}

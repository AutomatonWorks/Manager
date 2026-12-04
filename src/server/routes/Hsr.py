"""The HSR preset picker's server side: what HoYoLAB last read, and what a preset run of a stage type spends.

  GET  /api/hsr/prefill  -> {"available": false} | {"available": true, "powerCurrent", "powerMax", "echoLeft", "stale"}
  POST /api/hsr/preview  {typeId, amount, attemptsPerRun, echoLeft?}
                         -> {"unavailable": "Weekly Limit Reached"} | {"powerSpent", "attempts", "runs"}
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from automaton_manager.games.hsr import NotesPrefill, TrailblazePower
from automaton_manager.server import ServerContext

router = APIRouter()


class PreviewBody(BaseModel):
    typeId: int = Field(ge=min(TrailblazePower.TYPES), le=max(TrailblazePower.TYPES))
    amount: int = Field(ge=0, le=TrailblazePower.AMOUNT_MAX)
    attemptsPerRun: int = Field(default=TrailblazePower.ATTEMPTS_CAP, ge=1, le=TrailblazePower.ATTEMPTS_CAP)
    echoLeft: int | None = Field(default=None, ge=0)


@router.get("/api/hsr/prefill")
def Prefill(request: Request) -> dict:
    result, _updated, _error = ServerContext.FromRequest(request).notes.Snapshot()
    return NotesPrefill.Prefill(result)


@router.post("/api/hsr/preview")
def Preview(body: PreviewBody) -> dict:
    unavailable = TrailblazePower.Unavailable(body.typeId, body.echoLeft)
    if unavailable:
        return {"unavailable": unavailable}
    preview = TrailblazePower.Preview(body.typeId, body.amount, body.attemptsPerRun, body.echoLeft)
    return {"powerSpent": preview.spent, "attempts": preview.attempts, "runs": preview.runs}

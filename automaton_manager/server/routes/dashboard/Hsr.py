"""The HSR stage modal's server side: what HoYoLAB last read, and what a preset run of a stage type spends.

  POST /api/hsr/prefill  {uid?}
                         -> {"available": false} | {"available": true, "powerCurrent", "powerMax", "echoLeft", "stale"}
  POST /api/hsr/preview  {typeId, amount, attemptsPerRun, echoLeft?, weeklyEcho?, immersifiers?}
                         -> {"unavailable": "Weekly Limit Reached"} | {"powerSpent", "attempts", "runs", "echoSpent",
                             "echoAttempts", "immersifiers"}
                         the amount has 40 per Immersifier in it, like the one a pick carries; powerSpent and runs do not
  GET  /api/hsr/stage-image/{key}  -> the stage's PNG from the bundled copy, 404 without one
The UID goes in the body, never in a URL that logs keep.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from automaton_manager.games import StageImages
from automaton_manager.games.hsr import NotesPrefill, TrailblazePower
from automaton_manager.hoyolab.NoteCards import NoteOfAccount
from automaton_manager.server import ServerContext

router = APIRouter()


class PreviewBody(BaseModel):
    typeId: int = Field(ge=min(TrailblazePower.TYPES), le=max(TrailblazePower.TYPES))
    amount: int = Field(ge=0, le=TrailblazePower.AMOUNT_MAX)
    attemptsPerRun: int = Field(default=TrailblazePower.ATTEMPTS_CAP, ge=1, le=TrailblazePower.ATTEMPTS_CAP)
    echoLeft: int | None = Field(default=None, ge=0)
    # the account's Weekly Echo of War is on with a boss, so the run spends the week's attempts first
    weeklyEcho: bool = False
    # Ornament Extraction only
    immersifiers: int = Field(default=0, ge=0, le=99)


class PrefillBody(BaseModel):
    uid: str = Field(default="", pattern=r"^[0-9]{0,20}$")


@router.post("/api/hsr/prefill")
def Prefill(body: PrefillBody, request: Request) -> dict:
    notes = ServerContext.FromRequest(request).notes
    note = NoteOfAccount(notes.PolledResult(), notes.Snapshot()[0], NotesPrefill.GAME_KEY, body.uid)
    return NotesPrefill.Prefill(note)


@router.get("/api/hsr/stage-image/{key}")
def StageImage(key: str) -> FileResponse:
    return StageImages.Reply("hsr", key)


@router.post("/api/hsr/preview")
def Preview(body: PreviewBody) -> dict:
    unavailable = TrailblazePower.Unavailable(body.typeId, body.echoLeft)
    if unavailable:
        return {"unavailable": unavailable}
    immersifiers = body.immersifiers if (body.typeId == TrailblazePower.ORNAMENT_EXTRACTION) else 0
    step = TrailblazePower.Step(body.typeId)
    power = max(0, body.amount - (immersifiers * step))
    echo = TrailblazePower.WeeklyEcho(power, body.echoLeft) if body.weeklyEcho else TrailblazePower.NOTHING
    preview = TrailblazePower.Preview(body.typeId, body.amount - echo.spent, body.attemptsPerRun, body.echoLeft)
    preview = TrailblazePower.PayWithImmersifiers(preview, immersifiers, step)
    return {"powerSpent": preview.spent, "attempts": preview.attempts, "runs": preview.runs, "echoSpent": echo.spent,
            "echoAttempts": echo.attempts, "immersifiers": preview.immersifiers}

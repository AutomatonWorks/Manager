"""The stage modal's server side, for a client's ZZZ-style automaton. The catalog is the one in that automaton's
manifest (remoteSettings.stages), so a stage list is never older than the automaton's own.

  GET  /api/clients/{clientId}/zzz/stages?automaton=<app>   -> {"types": [{id, name, unit, coffee, cardsAdjustable,
                                                                presetAllowed, stages: [{id, name, burnout}]}]}
  POST /api/clients/{clientId}/zzz/preview                  -> {"batterySpent", "runs"} | {"notoriousRuns"}
  POST /api/clients/{clientId}/zzz/optimize                 -> {"applies": false} | {"applies": true, "espresso",
                                                                "cards", "cardsApply", "batterySpent", "runs"}
  POST /api/zzz/prefill  {uid?}                             -> {"available": false} | {"available": true,
                                                                "batteryCurrent", "batteryMax", "dailiesDone", "stale"}
  GET  /api/zzz/stage-image/{key}                           -> the stage's PNG from the bundled copy, 404 without one
The preset flow's amount is the prefill's battery: the run spends whatever the game holds, and HoYoLAB's last
reading is the Manager's only view of it.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from automaton_manager.games import StageImages
from automaton_manager.games.zzz import FlowPreview, NotesPrefill, StageCatalog, StageListing
from automaton_manager.hoyolab.NoteCards import NoteOfAccount
from automaton_manager.server import ServerContext

router = APIRouter()


class PickBody(BaseModel):
    automaton: str
    flow: Literal["combat", "interactive", "preset"]
    typeId: int
    stageId: int
    amount: int = Field(ge=0, le=9999)
    espresso: bool = False
    dailiesDone: bool = False
    cards: int = Field(default=5, ge=1, le=5)


def _Catalog(request: Request, clientId: str, automaton: str) -> dict[int, StageCatalog.StageType]:
    for client in ServerContext.FromRequest(request).registry.List():
        if client["clientId"] != clientId:
            continue
        for entry in client["automatons"]:
            if entry["id"] == automaton:
                raw = (entry.get("manifest") or {}).get("remoteSettings", {}).get("stages")
                if raw is None:
                    raise HTTPException(404, f"{automaton} has no stage catalog")
                try:
                    return StageCatalog.Parse(raw)
                except ValueError as error:
                    raise HTTPException(422, f"{automaton} has a bad stage catalog: {error}") from error
        raise HTTPException(404, f"{clientId} has no automaton {automaton}")
    raise HTTPException(404, "unknown client")


def _Pick(body: PickBody) -> FlowPreview.Pick:
    return FlowPreview.Pick(body.typeId, body.stageId, body.amount, body.espresso, body.cards)


class PrefillBody(BaseModel):
    uid: str = Field(default="", pattern=r"^[0-9]{0,20}$")


@router.post("/api/zzz/prefill")
def Prefill(body: PrefillBody, request: Request) -> dict:
    notes = ServerContext.FromRequest(request).notes
    note = NoteOfAccount(notes.PolledResult(), notes.Snapshot()[0], NotesPrefill.GAME_KEY, body.uid)
    return NotesPrefill.Prefill(note)


@router.get("/api/zzz/stage-image/{key}")
def StageImage(key: str) -> FileResponse:
    return StageImages.Reply("zzz", key)


@router.get("/api/clients/{clientId}/zzz/stages")
def Stages(clientId: str, automaton: str, request: Request) -> dict:
    return StageListing.Describe(_Catalog(request, clientId, automaton))


@router.post("/api/clients/{clientId}/zzz/preview")
def Preview(clientId: str, body: PickBody, request: Request) -> dict:
    types = _Catalog(request, clientId, body.automaton)
    try:
        return FlowPreview.Preview(types, body.flow, _Pick(body), body.dailiesDone)
    except FlowPreview.UnknownStage as error:
        raise HTTPException(422, str(error)) from error


@router.post("/api/clients/{clientId}/zzz/optimize")
def Optimize(clientId: str, body: PickBody, request: Request) -> dict:
    types = _Catalog(request, clientId, body.automaton)
    try:
        return FlowPreview.Optimize(types, body.flow, _Pick(body), body.dailiesDone)
    except FlowPreview.UnknownStage as error:
        raise HTTPException(422, str(error)) from error

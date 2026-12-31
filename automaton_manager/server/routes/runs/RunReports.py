"""The Report button of a client card.

  GET /api/clients/{clientId}/run_report -> {report: {runId, total, startedAt, endedAt, entries} | null, active,
                                             supported}

The reports are kept on the manager, not asked from the PC: a queue that ends in sleep has to be readable afterwards.
"""

from __future__ import annotations

from functools import partial

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from automaton_manager.server import ServerContext

router = APIRouter()
HISTORY = "/api/clients/{clientId}/run_history"
RUN = HISTORY + "/{runId}"
READ_SIZE = 64 * 1024


class PinBody(BaseModel):
    pinned: bool


@router.get("/api/clients/{clientId}/run_report")
def GetRunReport(clientId: str, request: Request) -> dict:
    return ServerContext.FromRequest(request).registry.RunReport(clientId)


@router.get(HISTORY)
def ListHistory(clientId: str, request: Request) -> dict:
    return {"runs": ServerContext.FromRequest(request).registry.history.List(clientId)}


@router.get(RUN)
def HistoryDetail(clientId: str, runId: str, request: Request) -> dict:
    detail = ServerContext.FromRequest(request).registry.history.Detail(clientId, runId)
    if detail is None:
        raise HTTPException(404, "Report not found")
    return detail


@router.put(RUN + "/pin")
def PinReport(clientId: str, runId: str, body: PinBody, request: Request) -> dict:
    if not ServerContext.FromRequest(request).registry.history.Pin(clientId, runId, body.pinned):
        raise HTTPException(404, "Report not found")
    return {"pinned": body.pinned}


@router.get(RUN + "/download")
def DownloadReport(clientId: str, runId: str, request: Request, name: str | None = None) -> StreamingResponse:
    file = ServerContext.FromRequest(request).registry.history.Download(clientId, runId, name)
    if file is None:
        raise HTTPException(404, "Report or file not found")
    if name is None:
        mediaType = "application/zip"
        name = f"report-{runId}.zip" if runId.isascii() and runId.isalnum() else "report.zip"
    else:
        mediaType = "image/jpeg" if name.endswith(".jpg") else "text/plain"
    headers = {"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store",
               "X-Content-Type-Options": "nosniff"}
    return StreamingResponse(iter(partial(file.read, READ_SIZE), b""), media_type=mediaType, headers=headers,
                             background=BackgroundTask(file.close))

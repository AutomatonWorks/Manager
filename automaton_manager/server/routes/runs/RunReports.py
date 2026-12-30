"""The Report button of a client card.

  GET /api/clients/{clientId}/run_report -> {report: {runId, total, startedAt, endedAt, entries} | null, active,
                                             supported}

The reports are kept on the manager, not asked from the PC: a queue that ends in sleep has to be readable afterwards.
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from automaton_manager.server import ServerContext

router = APIRouter()


@router.get("/api/clients/{clientId}/run_report")
def GetRunReport(clientId: str, request: Request) -> dict:
    return ServerContext.FromRequest(request).registry.RunReport(clientId)

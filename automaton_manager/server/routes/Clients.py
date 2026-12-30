"""The client list, removing a client, and what the dashboard remembers per client (Ultra's routes/clients.py).

  GET    /api/clients                        -> {clients: [...]}
  DELETE /api/clients/{clientId}             forgets the client and its staged queue
  GET    /api/dashboard_state                -> {clients: {<clientId>: {selection, queue, dismissedUpdates, updated}}}
  PUT    /api/dashboard_state/updates/dismiss  remembers the listed Manager, PC and automaton versions
  PUT    /api/dashboard_state/{clientId}     {selection?, queue?, dismissedUpdates?} -> that client's slice, merged

The dropdowns and the staged queue live on the manager on purpose: the same queue has to be visible from the phone
that staged it and the desktop that runs it (server.DashboardState).
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from automaton_manager.server import ServerContext

router = APIRouter()


class DashboardStateRequest(BaseModel):
    selection: dict | None = None
    queue: list | None = None
    # {automaton: version}: its update line is not shown again for that version
    dismissedUpdates: dict | None = None


class DismissUpdatesRequest(BaseModel):
    manager: str | None = None
    clients: dict[str, str]
    automatons: dict[str, dict[str, str]]


@router.put("/api/dashboard_state/updates/dismiss")
def DismissUpdates(body: DismissUpdatesRequest, request: Request) -> dict:
    ServerContext.FromRequest(request).dashboard.DismissUpdates(body.manager, body.clients, body.automatons)
    return {"ok": True}


@router.get("/api/clients")
def ListClients(request: Request) -> dict:
    registry = ServerContext.FromRequest(request).registry
    revision = request.headers.get("X-Manifest-Revision")
    if revision is not None:
        return registry.Poll(revision)
    return {"clients": registry.List()}


@router.delete("/api/clients/{clientId}")
def ForgetClient(clientId: str, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    if not context.registry.Forget(clientId):
        raise HTTPException(404, "unknown client")
    context.dashboard.Forget(clientId)
    return {"ok": True}


@router.get("/api/dashboard_state")
def GetDashboardState(request: Request) -> dict:
    return ServerContext.FromRequest(request).dashboard.Load()


@router.put("/api/dashboard_state/{clientId}")
def PutDashboardState(clientId: str, body: DashboardStateRequest, request: Request) -> dict:
    return ServerContext.FromRequest(request).dashboard.Update(clientId, selection=body.selection, queue=body.queue,
                                                               dismissedUpdates=body.dismissedUpdates)

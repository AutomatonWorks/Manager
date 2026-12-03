from fastapi import APIRouter, HTTPException, Request

from automaton_manager.server import ServerContext

router = APIRouter()


@router.get("/api/clients")
def ListClients(request: Request) -> dict:
    return {"clients": ServerContext.FromRequest(request).registry.List()}


@router.delete("/api/clients/{clientId}")
def ForgetClient(clientId: str, request: Request) -> dict:
    if not ServerContext.FromRequest(request).registry.Forget(clientId):
        raise HTTPException(404, "unknown client")
    return {"ok": True}

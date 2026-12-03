from fastapi import APIRouter, Request

from automaton_manager.server import ServerContext

router = APIRouter()


@router.get("/api/clients")
def ListClients(request: Request) -> dict:
    return {"clients": ServerContext.FromRequest(request).registry.List()}

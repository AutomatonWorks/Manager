from fastapi import APIRouter, Request

from automaton_manager import VERSION
from automaton_manager.server import ServerContext

router = APIRouter()


@router.get("/api/health")
def Health(request: Request) -> dict:
    # open, so the desktop can show a remote server's phone access without its login
    return {"status": "ok", "version": VERSION,
            "phoneAccess": ServerContext.FromRequest(request).phoneAccess.Health()}

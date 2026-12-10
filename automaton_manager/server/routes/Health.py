from fastapi import APIRouter

from automaton_manager import VERSION

router = APIRouter()


@router.get("/api/health")
def Health() -> dict:
    return {"status": "ok", "version": VERSION}

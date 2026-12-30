"""The stage pictures of the stage modals, from the Manager's own copy of each game's (scripts/SyncStageImages.py and the
Stage images workflow keep it current), so they show while the PC is off."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse

GAMES = Path(__file__).resolve().parent
# an image key names a file in the bundled images folder, so it never carries a path
IMAGE_KEY = re.compile(r"[A-Za-z0-9_-]+")
# a new game version only adds images; a changed one keeps its name, so a day's staleness is the worst case
IMAGE_HEADERS = {"Cache-Control": "max-age=86400"}


def Reply(game: str, key: str) -> FileResponse:
    """The PNG, 404 without one."""
    path = GAMES / game / "images" / f"{key}.png"
    if (not IMAGE_KEY.fullmatch(key)) or (not path.is_file()):
        raise HTTPException(404, "no image for that stage")
    return FileResponse(path, media_type="image/png", headers=IMAGE_HEADERS)

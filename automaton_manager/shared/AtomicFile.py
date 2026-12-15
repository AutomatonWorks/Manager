"""Writes a file so a reader never sees it half written: a temp file beside it, then one rename."""

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path

# Windows refuses the rename while a reader holds the target open: it gets a few short tries
REPLACE_TRIES = 20
REPLACE_PAUSE_SECONDS = 0.025


def WriteTextAtomic(path: Path, text: str) -> None:
    WriteBytesAtomic(path, text.encode("utf-8"))


def WriteBytesAtomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, tempName = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
        _Replace(tempName, path)
    except BaseException:
        Path(tempName).unlink(missing_ok=True)
        raise


def _Replace(tempName: str, path: Path) -> None:
    for attempt in range(REPLACE_TRIES):
        try:
            os.replace(tempName, path)
            return
        except PermissionError:
            if attempt == (REPLACE_TRIES - 1):
                raise
            time.sleep(REPLACE_PAUSE_SECONDS)

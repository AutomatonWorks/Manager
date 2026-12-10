"""Writes a file so a reader never sees it half written: a temp file beside it, then one rename."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def WriteTextAtomic(path: Path, text: str) -> None:
    WriteBytesAtomic(path, text.encode("utf-8"))


def WriteBytesAtomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, tempName = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
        os.replace(tempName, path)
    except BaseException:
        Path(tempName).unlink(missing_ok=True)
        raise

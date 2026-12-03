"""Where the Manager keeps its data: next to the exe when frozen, else data/ at the repo root (gitignored)."""

from __future__ import annotations

import sys
from pathlib import Path


def DefaultDataDir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent.parent / "data"

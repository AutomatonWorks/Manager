"""Where the Manager keeps its data: AUTOMATON_MANAGER_DATA_DIR when set (the Docker image sets /data), else next to
the exe when frozen, else data/ at the repo root (gitignored)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

DATA_DIR_VARIABLE = "AUTOMATON_MANAGER_DATA_DIR"


def DefaultDataDir() -> Path:
    fromEnvironment = os.environ.get(DATA_DIR_VARIABLE, "")
    if fromEnvironment != "":
        return Path(fromEnvironment)
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent.parent / "data"

"""Stall watchdog (Ultra's client/stall_watchdog.py): the automatons log constantly at INFO, so a log file that stays
quiet for the stall timeout means the run is stuck, whatever the game window says."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path


def LogPaths(dataDir: Path, app: str) -> tuple[Path, Path]:
    """commons' FileHelper.GetLogFileLocation: logs\\<App.name>.log in the data folder for the built exe, the data
    folder itself when it runs from source."""
    return dataDir / "logs" / f"{app}.log", dataDir / f"{app}.log"


def LogSignature(paths: tuple[Path, ...]) -> tuple[int, float] | None:
    """(size, modification time) of the first log that exists, or None when there is none yet."""
    for path in paths:
        try:
            stat = path.stat()
        except OSError:
            continue
        return stat.st_size, stat.st_mtime
    return None


class StallWatchdog:
    def __init__(self, signature: Callable[[], tuple | None], stallAfter: int) -> None:
        self._signature = signature
        # seconds; 0 turns the watchdog off
        self.stallAfter = stallAfter
        self._lastSignature: tuple | None = None
        self._lastActivity = time.monotonic()

    def Poll(self) -> bool:
        """True once the log has been quiet for the stall timeout."""
        if not self.stallAfter:
            return False
        signature = self._signature()
        if (signature is not None) and (signature != self._lastSignature):
            self._lastSignature = signature
            self._lastActivity = time.monotonic()
            return False
        return (time.monotonic() - self._lastActivity) >= self.stallAfter

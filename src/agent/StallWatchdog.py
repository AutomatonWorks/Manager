"""Stall watchdog (Ultra's client/stall_watchdog.py): the automatons log constantly, so a quiet log file hints that
the game is stuck although the run still goes. A quiet log alone never decides it: the game window is asked whether
it still pumps messages, and only a hung window counts."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

# how often the window is asked again once the log went quiet
STALL_RECHECK_SECONDS = 15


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
    def __init__(self, signature: Callable[[], tuple | None], stallAfter: int, isHung: Callable[[], bool],
                 info: Callable[[str], None]) -> None:
        self._signature = signature
        # seconds; 0 turns the watchdog off
        self.stallAfter = stallAfter
        self._isHung = isHung
        self._info = info
        self._lastSignature: tuple | None = None
        self._lastActivity = time.monotonic()
        self._lastStallCheck = 0.0
        self._warnedQuiet = False

    def Poll(self) -> bool:
        """True once the game is judged stuck."""
        if not self.stallAfter:
            return False
        signature = self._signature()
        if (signature is not None) and (signature != self._lastSignature):
            self._lastSignature = signature
            self._lastActivity = time.monotonic()
            return False
        if (time.monotonic() - self._lastActivity) < self.stallAfter:
            return False
        # At a low log level a healthy run writes nothing for many minutes, and calling that "stuck" is how a good
        # run got cut short. A game that hangs while still pumping messages is left to the launch timeout.
        now = time.monotonic()
        if (now - self._lastStallCheck) < STALL_RECHECK_SECONDS:
            return False
        self._lastStallCheck = now
        if self._isHung():
            return True
        if not self._warnedQuiet:
            self._warnedQuiet = True
            self._info(f"Log has been quiet for {int(now - self._lastActivity)}s, but the "
                       f"game window is still responding - carrying on.")
        return False

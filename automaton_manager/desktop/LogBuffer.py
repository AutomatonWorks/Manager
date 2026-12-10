"""The last lines of this process's log, for the desktop window's log box: from the level the window picked
(LOG_LEVELS; Warning until it does), plus the INFO lines marked SHOWN_IN_WINDOW (shared.WindowLog) at any level."""

from __future__ import annotations

import logging
import threading
from collections import deque

MAX_LINES = 500
# what the window's Settings > Log level offers, by the name desktop.json keeps
LOG_LEVELS = {"INFO": "Info", "WARNING": "Warning", "ERROR": "Error"}
DEFAULT_LEVEL = "WARNING"
FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
# uvicorn logs its everyday lines (startup, every connection) under "uvicorn.error"; shown so they don't read as errors
DISPLAY_NAMES = {"uvicorn.error": "uvicorn"}


class _Formatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        # a copy: the other handlers keep the real logger name
        shown = logging.makeLogRecord(record.__dict__)
        shown.name = DISPLAY_NAMES.get(record.name, record.name)
        return super().format(shown)


class LogBuffer(logging.Handler):
    def __init__(self, maxLines: int = MAX_LINES) -> None:
        super().__init__()
        self.setFormatter(_Formatter(FORMAT, "%H:%M:%S"))
        # not the handler's own level: the logger drops a record below it before the mark can be seen
        self.shownLevel = logging.getLevelName(DEFAULT_LEVEL)
        self._lines: deque[str] = deque(maxlen=maxLines)
        self._guard = threading.Lock()
        # bumped on every line, so the window repaints only when something new arrived
        self.count = 0

    def SetShownLevel(self, level: str) -> None:
        self.shownLevel = logging.getLevelName(level)

    def ShownLevelName(self) -> str:
        return logging.getLevelName(self.shownLevel)

    def filter(self, record: logging.LogRecord) -> bool:
        shown = (record.levelno >= self.shownLevel) or getattr(record, "shownInWindow", False)
        return bool(shown and super().filter(record))

    def emit(self, record: logging.LogRecord) -> None:
        line = self.format(record)
        with self._guard:
            self._lines.append(line)
            self.count += 1

    def Lines(self) -> list[str]:
        with self._guard:
            return list(self._lines)

    def Since(self, shownCount: int) -> tuple[list[str], int]:
        """The lines logged after the first `shownCount` (as many as are still kept), and the count to pass next."""
        with self._guard:
            fresh = min(max(self.count - shownCount, 0), len(self._lines))
            return list(self._lines)[len(self._lines) - fresh:], self.count

"""The last lines of this process's log, for the desktop window's log box."""

from __future__ import annotations

import logging
import threading
from collections import deque

MAX_LINES = 500
FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"


class LogBuffer(logging.Handler):
    def __init__(self, maxLines: int = MAX_LINES) -> None:
        super().__init__()
        self.setFormatter(logging.Formatter(FORMAT, "%H:%M:%S"))
        self._lines: deque[str] = deque(maxlen=maxLines)
        self._guard = threading.Lock()
        # bumped on every line, so the window repaints only when something new arrived
        self.count = 0

    def emit(self, record: logging.LogRecord) -> None:
        line = self.format(record)
        with self._guard:
            self._lines.append(line)
            self.count += 1

    def Lines(self) -> list[str]:
        with self._guard:
            return list(self._lines)

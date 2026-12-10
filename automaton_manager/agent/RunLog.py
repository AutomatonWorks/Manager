"""What the current run has logged so far, kept in memory for the dashboard's Log button (Ultra's log_lines deque and
its get_log command). Pulled on demand, never streamed: nothing is relayed or stored while nobody is looking."""

from __future__ import annotations

import logging
import threading
from collections import deque

MAX_LINES = 400
# the run's own lines and the agent's (starting, settings writes, closing games)
LOGGERS = ("automaton_manager.run", "automaton_manager.agent")


class RunLog(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        # the debug log file turns these loggers down to DEBUG; the dashboard's Log stays at the run's own lines
        self.setLevel(logging.INFO)
        self._lines: deque[dict] = deque(maxlen=MAX_LINES)
        self._guard = threading.Lock()

    def emit(self, record: logging.LogRecord) -> None:
        with self._guard:
            self._lines.append({"t": record.created, "level": record.levelname, "msg": record.getMessage()})

    def Lines(self) -> list[dict]:
        with self._guard:
            return list(self._lines)

    def Clear(self) -> None:
        with self._guard:
            self._lines.clear()

    def Attach(self) -> None:
        for name in LOGGERS:
            logging.getLogger(name).addHandler(self)

    def Detach(self) -> None:
        for name in LOGGERS:
            logging.getLogger(name).removeHandler(self)

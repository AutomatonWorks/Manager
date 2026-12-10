"""The desktop client's verbose log on disk (Settings > Write a debug log file, off by default): everything the app
logs, DEBUG included, whatever the log box shows, in logs/ inside the data folder, rotated and zipped."""

from __future__ import annotations

import logging
from pathlib import Path

from automaton_manager.shared.ZippingLogFile import ZippingLogFile

FILE_NAME = "automaton_manager.log"
# the app's own loggers go down to DEBUG; the libraries (websockets, uvicorn, aiortc) stay at the root's INFO, their
# DEBUG is every frame and packet
APP_LOGGER = "automaton_manager"


class DebugLogFile:
    def __init__(self, dataDir: Path) -> None:
        self.path = dataDir / "logs" / FILE_NAME
        self._handler: ZippingLogFile | None = None

    def IsEnabled(self) -> bool:
        return self._handler is not None

    def Enable(self) -> None:
        if self._handler is not None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._handler = ZippingLogFile(self.path)
        self._handler.setLevel(logging.DEBUG)
        logging.getLogger().addHandler(self._handler)
        logging.getLogger(APP_LOGGER).setLevel(logging.DEBUG)

    def Disable(self) -> None:
        if self._handler is None:
            return
        logging.getLogger(APP_LOGGER).setLevel(logging.NOTSET)
        logging.getLogger().removeHandler(self._handler)
        self._handler.close()
        self._handler = None

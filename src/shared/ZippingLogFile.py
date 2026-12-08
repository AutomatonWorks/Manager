"""A size-rotating log file that zips what it rotates (Ultra's shared/logrotate.py). stdlib's RotatingFileHandler
already does the size check and shifts the old files along; all it lacks is compression."""

from __future__ import annotations

import logging
import os
import threading
import zipfile
from logging.handlers import RotatingFileHandler
from pathlib import Path

MAX_BYTES = 5 * 1024 * 1024
# .log.1.zip ... .log.5.zip; older ones are dropped
KEEP = 5
FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"


def _ZipAndDrop(plain: str, dest: str, arcname: str) -> None:
    """Zipped first and removed second: a failure part-way leaves the log, never a hole."""
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(plain, arcname=arcname)
    os.remove(plain)


class ZippingLogFile(RotatingFileHandler):
    """The rotation runs with the handler's lock held, so it only renames; the deflate happens on a thread of its own
    and holds no logging call up."""

    def __init__(self, path: Path, maxBytes: int = MAX_BYTES, keep: int = KEEP) -> None:
        super().__init__(path, maxBytes=maxBytes, backupCount=keep, encoding="utf-8")
        self.namer = lambda name: name + ".zip"
        self.setFormatter(logging.Formatter(FORMAT))
        self._zipping: threading.Thread | None = None

    def doRollover(self) -> None:
        # the shift renames .1.zip along, so the previous zip must be complete; this only waits when two rotations
        # come back to back
        self._WaitForZip()
        super().doRollover()

    def rotate(self, source: str, dest: str) -> None:
        plain = dest.removesuffix(".zip")
        os.replace(source, plain)
        self._zipping = threading.Thread(target=_ZipAndDrop, args=(plain, dest, os.path.basename(source)),
                                         name="log-zip")
        self._zipping.start()

    def close(self) -> None:
        self._WaitForZip()
        super().close()

    def _WaitForZip(self) -> None:
        if self._zipping is not None:
            self._zipping.join()

"""The Windows exe's own update: whether a newer release is out, and installing it (downloaded on a worker thread, then
handed to the owner, the desktop window, which swaps the exe and restarts; see ExeSwap).

Only the built exe updates itself. Run from source (or on Linux) nothing is checked and nothing is reported.
Used from three places: the window (banner, tray toast), the agent (reports it to the manager, takes the web card's
Update) and the timer that checks every CHECK_HOURS."""

from __future__ import annotations

import logging
import sys
import threading
from collections.abc import Callable
from pathlib import Path

from automaton_manager import VERSION
from automaton_manager.updates import ExeSwap, Published, Versions
from automaton_manager.updates.Published import Release

CHECK_HOURS = 6

IDLE = "idle"
DOWNLOADING = "downloading"
FAILED = "failed"

log = logging.getLogger("automaton_manager.updates")

type LatestRelease = Callable[[], Release | None]
type DownloadRelease = Callable[[Release, Path], None]


def RunningExe() -> Path | None:
    return Path(sys.executable) if getattr(sys, "frozen", False) else None


class ExeUpdater:
    def __init__(self, exePath: Path | None, latestRelease: LatestRelease = Published.LatestRelease,
                 download: DownloadRelease = ExeSwap.Download) -> None:
        # None: not the exe, so nothing to update
        self.exePath = exePath
        self._latestRelease = latestRelease
        self._download = download
        self._lock = threading.Lock()
        self._release: Release | None = None
        self._state = IDLE
        self._error = ""
        # called on the download thread with the downloaded file; the owner swaps the exe and restarts
        self.onReady: Callable[[Path], None] | None = None

    def Check(self) -> Release | None:
        """Blocking (network): the newer release, if any. A failed lookup keeps what the last one found."""
        try:
            return self.CheckOrRaise()
        except (OSError, ValueError) as error:
            log.info("could not check for a newer version: %s", error)
            return self.Available()

    def CheckOrRaise(self) -> Release | None:
        """Check for About's Check for updates, which says why a lookup failed: raises OSError or ValueError."""
        if self.exePath is None:
            return None
        release = self._latestRelease()
        newer = release if ((release is not None) and Versions.IsNewer(release.version, VERSION)) else None
        with self._lock:
            self._release = newer
        return newer

    def Available(self) -> Release | None:
        with self._lock:
            return self._release

    def Report(self) -> dict | None:
        """What the manager and its web card see (WireProtocol.UPDATE)."""
        with self._lock:
            if self._release is None:
                return None
            report = {"available": self._release.version, "state": self._state}
            if self._state == FAILED:
                report["error"] = self._error
            return report

    def State(self) -> tuple[str, str]:
        with self._lock:
            return self._state, self._error

    def StartInstall(self) -> dict:
        """Starts the download and answers at once (an order's reply shape)."""
        with self._lock:
            release = self._release
            if (self.exePath is None) or (release is None):
                return {"ok": False, "error": "refused", "detail": "There is no update to install on this PC."}
            if self._state == DOWNLOADING:
                return {"ok": True, "detail": "The update is already downloading."}
            self._state, self._error = DOWNLOADING, ""
        threading.Thread(target=self._Install, args=(release, self.exePath), name="manager-update",
                         daemon=True).start()
        return {"ok": True}

    def _Install(self, release: Release, exePath: Path) -> None:
        target = ExeSwap.DownloadPath(exePath)
        log.info("downloading Automaton Manager %s", release.version)
        try:
            self._download(release, target)
        except (OSError, ValueError) as error:
            self.Failed(f"The download failed: {error}")
            return
        if self.onReady is None:
            target.unlink(missing_ok=True)
            self.Failed("This app cannot restart itself.")
            return
        self.onReady(target)

    def Failed(self, error: str) -> None:
        log.warning("update failed: %s", error)
        with self._lock:
            self._state, self._error = FAILED, error

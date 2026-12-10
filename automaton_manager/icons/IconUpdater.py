"""The thread that keeps the library fresh: downloads it the moment the manager starts if it is not there yet, then
checks every hour and updates once a week. Its progress is what the status route reports."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from automaton_manager.icons import IconStore, LibrarySync
from automaton_manager.icons.NpmSource import Fetch, Fetcher

log = logging.getLogger("automaton_manager.icons")

TICK_SECONDS = 3600
RETRY_SECONDS = 10 * 60
STOP_WAIT_SECONDS = 10

_updaters: dict[Path, IconUpdater] = {}


class IconUpdater(threading.Thread):
    def __init__(self, root: Path, fetcher: Fetcher = Fetch) -> None:
        super().__init__(daemon=True, name="manager-icons")
        self.root = root
        self.syncing = False
        self.lastError = ""
        self._fetcher = fetcher
        self._stopEvent = threading.Event()

    def run(self) -> None:
        while True:
            delay = TICK_SECONDS
            try:
                if LibrarySync.Due(self.root):
                    self.syncing = True
                    LibrarySync.Sync(self.root, self._fetcher)
                self.lastError = ""
            except Exception as error:
                self.lastError = str(error)
                log.error("icon library sync failed, retrying in %dmin: %s", RETRY_SECONDS // 60, error)
                delay = RETRY_SECONDS
            finally:
                self.syncing = False
            if self._stopEvent.wait(delay):
                return

    def Stop(self) -> None:
        """Also waits for a run in progress (bounded): one still opening the library after shutdown would be writing
        into a data folder that a backup, a reset or a test may already be reading or removing."""
        self._stopEvent.set()
        self.join(STOP_WAIT_SECONDS)


def StartWeeklySync(dataDir: Path, fetcher: Fetcher = Fetch) -> IconUpdater:
    """Starts the updater and returns it; call Stop() on shutdown."""
    updater = IconUpdater(IconStore.LibraryDir(dataDir), fetcher)
    _updaters[updater.root] = updater
    updater.start()
    return updater


def Status(root: Path) -> dict:
    """What the picker needs to say "still downloading", and what an operator needs to see why it is not."""
    updater = _updaters.get(root)
    with IconStore.Connect(root) as db:
        release = IconStore.GetState(db, "release")
        updated = IconStore.GetState(db, "updated")
        packs = db.execute("SELECT COUNT(*) FROM packs").fetchone()[0]
    return {
        "ready": release is not None,
        "packs": packs,
        "release": release,
        "updated": float(updated) if (updated is not None) else None,
        "due": LibrarySync.Due(root),
        "scheduled": (updater is not None) and updater.is_alive(),
        "syncing": (updater is not None) and updater.syncing,
        "lastError": updater.lastError if (updater is not None) else "",
    }

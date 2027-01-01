"""The server's own update check, for a server running in a container (the image sets AUTOMATON_MANAGER_CONTAINER).
Every CHECK_HOURS it reads the image tags on ghcr.io; a version newer than its own shows in the web UI's update card
(GET /api/update) and is announced once by browser push. The container is never updated from here: the user pulls the
new image, or their container manager does.

Outside a container (the Windows exe's standalone server, a checkout) there is nothing to check: the exe updates
itself as a client (desktop.update)."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
from collections.abc import Callable
from pathlib import Path

from automaton_manager import VERSION
from automaton_manager.shared.AtomicFile import WriteTextAtomic
from automaton_manager.updates import Versions
from automaton_manager.webpush.ShownPushes import Close, ShownPushes

CONTAINER_VARIABLE = "AUTOMATON_MANAGER_CONTAINER"
CHECK_HOURS = 6
# the version already announced by push, so a restart does not announce it again
NOTIFIED_FILE = "update_notified.json"
SHOWN_FILE = "shown_server_update.json"

log = logging.getLogger("automaton_manager.server")

type LatestImage = Callable[[], str | None]
type Notify = Callable[[str, str, str], int]


def InContainer() -> bool:
    return os.environ.get(CONTAINER_VARIABLE, "") == "1"


class ServerUpdates:
    def __init__(self, dataDir: Path, latestImage: LatestImage, notify: Notify, close: Close,
                 inContainer: bool) -> None:
        self._path = dataDir / NOTIFIED_FILE
        self._latestImage = latestImage
        self._notify = notify
        self._close = close
        self._shown = ShownPushes(dataDir / SHOWN_FILE)
        self.inContainer = inContainer
        self._latest: str | None = None
        self._lock = threading.Lock()

    def State(self) -> dict:
        with self._lock:
            latest = self._latest
        available = (latest is not None) and Versions.IsNewer(latest, VERSION)
        return {"current": VERSION, "latest": latest, "available": available,
                "kind": "image" if self.inContainer else "none"}

    def CheckOnce(self) -> None:
        """Blocking (network). A failed lookup keeps what the last one found."""
        self._shown.CloseOutdated(lambda about: Versions.IsNewer(about["version"], VERSION), self._close)
        try:
            latest = self._latestImage()
        except (OSError, ValueError) as error:
            log.info("could not check for a newer image: %s", error)
            return
        with self._lock:
            self._latest = latest
        if (latest is not None) and Versions.IsNewer(latest, VERSION) and (latest != self._Notified()):
            if self._notify(f"Automaton Manager {latest} is available", "", "update:manager"):
                self._shown.Add("update:manager", {"version": latest})
            self._SetNotified(latest)

    async def RunChecks(self) -> None:
        """Runs until cancelled; checks at once, then every CHECK_HOURS."""
        while True:
            await asyncio.to_thread(self.CheckOnce)
            await asyncio.sleep(CHECK_HOURS * 3600)

    def _Notified(self) -> str:
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ""
        return str(saved.get("version", "")) if isinstance(saved, dict) else ""

    def _SetNotified(self, version: str) -> None:
        WriteTextAtomic(self._path, json.dumps({"version": version}) + "\n")

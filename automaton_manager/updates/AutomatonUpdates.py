"""Newer releases of the automatons the PCs have. Every CHECK_HOURS it reads the latest GitHub release of each repo the
known PCs' manifests name (release_repo), keeps it for the web UI's update card (GET /api/automaton-updates) and pushes
once per new version while some PC still has an older one.

Nothing is installed from here: an automaton started by hand on its PC offers its own update (commons AppUpdater).
A manifest without release_repo (an automaton older than the field) is never checked."""

from __future__ import annotations

import asyncio
import json
import logging
import threading
from collections.abc import Callable
from pathlib import Path

from automaton_manager.shared.AtomicFile import WriteTextAtomic
from automaton_manager.updates import Published, Versions
from automaton_manager.updates.Published import Release

CHECK_HOURS = 6
# {repo: the version already announced by push}, so a restart does not announce it again
NOTIFIED_FILE = "automaton_updates_notified.json"

log = logging.getLogger("automaton_manager.server")

# (repo, exe asset name) -> its latest release carrying that exe
type ReleaseLookup = Callable[[str, str], Release | None]
# the clients as ClientRegistry.List gives them
type KnownClients = Callable[[], list[dict]]
type Notify = Callable[[str, str], int]


def LatestRelease(repo: str, asset: str) -> Release | None:
    return Published.LatestRelease(Published.Fetch, repo, asset)


class _Installed:
    """One repo as the PCs have it: the app's name and each PC's version."""

    def __init__(self, app: str) -> None:
        self.app = app
        self.versions: list[tuple[str, str]] = []


def _InstalledByRepo(clients: list[dict]) -> dict[str, _Installed]:
    found: dict[str, _Installed] = {}
    for client in clients:
        for automaton in client.get("automatons") or []:
            manifest = automaton.get("manifest") or {}
            repo = manifest.get("releaseRepo") or ""
            if not repo:
                continue
            installed = found.setdefault(repo, _Installed(manifest.get("app", "")))
            installed.versions.append((str(client.get("name", "")), str(manifest.get("appVersion", ""))))
    return found


class AutomatonUpdates:
    def __init__(self, dataDir: Path, clients: KnownClients, latestRelease: ReleaseLookup, notify: Notify) -> None:
        self._path = dataDir / NOTIFIED_FILE
        self._clients = clients
        self._latestRelease = latestRelease
        self._notify = notify
        # {repo: {version, url}}
        self._releases: dict[str, dict] = {}
        self._lock = threading.Lock()

    def Releases(self) -> dict[str, dict]:
        with self._lock:
            return {repo: dict(release) for repo, release in self._releases.items()}

    def CheckOnce(self) -> None:
        """Blocking (network). A repo whose lookup fails keeps what the last one found."""
        notified = self._Notified()
        for repo, installed in _InstalledByRepo(self._clients()).items():
            try:
                release = self._latestRelease(repo, f"{installed.app}.exe")
            except (OSError, ValueError) as error:
                log.info("could not check %s for a newer release: %s", repo, error)
                continue
            if release is None:
                continue
            with self._lock:
                self._releases[repo] = {"version": release.version, "url": release.pageUrl}
            behind = [f"{name} has {version}" for name, version in installed.versions
                      if Versions.IsNewer(release.version, version)]
            if behind and (notified.get(repo) != release.version):
                self._notify(f"{installed.app} {release.version} is available",
                             f"{', '.join(behind)}. Open it by hand on that PC to update it.")
                notified[repo] = release.version
                self._SetNotified(notified)

    async def RunChecks(self) -> None:
        """Runs until cancelled; checks at once, then every CHECK_HOURS."""
        while True:
            await asyncio.to_thread(self.CheckOnce)
            await asyncio.sleep(CHECK_HOURS * 3600)

    def _Notified(self) -> dict[str, str]:
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return {str(repo): str(version) for repo, version in saved.items()} if isinstance(saved, dict) else {}

    def _SetNotified(self, notified: dict[str, str]) -> None:
        WriteTextAtomic(self._path, json.dumps(notified) + "\n")

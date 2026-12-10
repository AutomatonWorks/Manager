"""Downloads the library from npm into the store. The release is only marked done once every pack made it, so a sync
cut short resumes where it stopped: packs already at the current version cost one manifest request each. Unicode
emoji live in the same store under the "emoji" prefix, as names and code points only (the browser draws them)."""

from __future__ import annotations

import json
import logging
import sqlite3
import time
import zlib
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

from automaton_manager.icons import IconStore, NpmSource
from automaton_manager.icons.IconValue import EMOJI_PREFIX
from automaton_manager.icons.NpmSource import Fetcher

log = logging.getLogger("automaton_manager.icons")

DOWNLOAD_WORKERS = 8
UPDATE_EVERY = 168 * 3600


def _PackRows(prefix: str, data: dict) -> tuple[list[tuple], list[bytes]]:
    icons = sorted((data.get("icons") or {}).items())
    rows: list[tuple] = []
    chunks: list[bytes] = []
    size = IconStore.CHUNK_SIZE
    for start in range(0, len(icons), size):
        part = dict(icons[start:start + size])
        for pos, (name, body) in enumerate(part.items(), start):
            rows.append((prefix, name, pos, name, len(chunks), None, int(not body.get("hidden"))))
        chunks.append(zlib.compress(json.dumps(part, separators=(",", ":")).encode()))
    for name, alias in (data.get("aliases") or {}).items():
        rows.append((prefix, name, len(rows), name, None, json.dumps(alias), 0))
    return rows, chunks


def _ReplacePack(db: sqlite3.Connection, prefix: str, version: str, info: dict, rows: list[tuple],
                 chunks: list[bytes], size: tuple[int | None, int | None] = (None, None)) -> None:
    with db:   # one transaction: a reader sees the old pack or the new one, never half of each
        db.execute("DELETE FROM names WHERE prefix = ?", (prefix,))
        db.execute("DELETE FROM chunks WHERE prefix = ?", (prefix,))
        db.executemany("INSERT INTO chunks VALUES (?, ?, ?)", [(prefix, n, blob) for n, blob in enumerate(chunks)])
        db.executemany("INSERT INTO names VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        db.execute("INSERT OR REPLACE INTO packs VALUES (?, ?, ?, ?, ?)",
                   (prefix, version, json.dumps(info), size[0], size[1]))


def _DownloadPack(fetcher: Fetcher, prefix: str, storedVersion: str | None) -> tuple | None:
    """Everything but the database write, run in a download worker: SQLite takes one writer at a time anyway."""
    manifest = NpmSource.Manifest(fetcher, NpmSource.PACK_PACKAGE + prefix)
    if manifest is None:
        log.debug("icon pack %s has no npm package, skipped", prefix)
        return None
    if manifest["version"] == storedVersion:
        return None
    data = json.loads(NpmSource.PackageFile(fetcher, manifest, "package/icons.json"))
    rows, chunks = _PackRows(prefix, data)
    return manifest["version"], rows, chunks, (data.get("width"), data.get("height"))


def _SyncPacks(db: sqlite3.Connection, fetcher: Fetcher, packs: dict) -> None:
    """At most DOWNLOAD_WORKERS packs in flight: queueing them all at once would let finished packs pile up in memory
    faster than they are written. A failed pack does not stop the others; the sync raises once they are done."""
    stored = dict(db.execute("SELECT prefix, version FROM packs"))
    pending = list(packs.items())
    running: dict = {}
    failed: list[str] = []
    with ThreadPoolExecutor(DOWNLOAD_WORKERS, thread_name_prefix="manager-icons-dl") as pool:
        while pending or running:
            while pending and (len(running) < DOWNLOAD_WORKERS):
                prefix, info = pending.pop(0)
                running[pool.submit(_DownloadPack, fetcher, prefix, stored.get(prefix))] = (prefix, info)
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            for future in done:
                prefix, info = running.pop(future)
                try:
                    got = future.result()
                except Exception as error:   # keep what the other workers bring in
                    failed.append(f"{prefix} ({error})")
                    continue
                if got:
                    version, rows, chunks, size = got
                    _ReplacePack(db, prefix, version, info, rows, chunks, size)
                    log.debug("icon pack %s %s stored (%d names)", prefix, version, len(rows))
    if failed:
        raise RuntimeError("icon packs failed to download: " + ", ".join(failed))


def _Codepoints(emoji: str) -> str:
    return "-".join(f"{ord(char):x}" for char in emoji)


def _SyncEmoji(db: sqlite3.Connection, fetcher: Fetcher) -> None:
    manifest = NpmSource.Manifest(fetcher, NpmSource.EMOJI_PACKAGE)
    if (manifest is None) or (IconStore.StoredVersion(db, EMOJI_PREFIX) == manifest["version"]):
        return
    data = json.loads(NpmSource.PackageFile(fetcher, manifest, "package/data-by-emoji.json"))
    rows = [(EMOJI_PREFIX, _Codepoints(emoji), pos, meta["name"].lower(), None, None, 1)
            for pos, (emoji, meta) in enumerate(data.items())]
    info = {"name": "Unicode emoji", "total": len(rows), "category": "Emoji"}
    _ReplacePack(db, EMOJI_PREFIX, manifest["version"], info, rows, [])
    log.debug("unicode emoji %s stored (%d)", manifest["version"], len(rows))


def Sync(root: Path, fetcher: Fetcher = NpmSource.Fetch) -> None:
    """Brings the library up to date and stamps the "updated" marker."""
    with IconStore.Connect(root) as db:
        _SyncEmoji(db, fetcher)
        release = NpmSource.Manifest(fetcher, NpmSource.RELEASE_PACKAGE)["version"]
        if IconStore.GetState(db, "release") != release:
            collections = NpmSource.PackageFile(fetcher, NpmSource.Manifest(fetcher, NpmSource.COLLECTIONS_PACKAGE),
                                                "package/collections.json")
            visible = {prefix: info for prefix, info in json.loads(collections).items() if not info.get("hidden")}
            _SyncPacks(db, fetcher, visible)
            IconStore.SetState(db, "release", release)
            log.debug("icon library synced to %s %s", NpmSource.RELEASE_PACKAGE, release)
        IconStore.SetState(db, "updated", str(time.time()))


def Due(root: Path) -> bool:
    """True when the library was never fully downloaded, or its last update is over UPDATE_EVERY old."""
    with IconStore.Connect(root) as db:
        if IconStore.GetState(db, "release") is None:
            return True
        updated = IconStore.GetState(db, "updated")
        return (updated is None) or ((time.time() - float(updated)) > UPDATE_EVERY)

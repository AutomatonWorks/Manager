"""The stored backups: scheduled and manual ones land in one folder, <data>/backups, so they outlive a browser and can
be listed for Restore. The file name carries the time and the origin, so listing is a folder scan instead of opening
every file.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from automaton_manager.backups import BackupBundle
from automaton_manager.server.ServerContext import ServerContext
from automaton_manager.shared.AtomicFile import WriteTextAtomic

log = logging.getLogger("automaton_manager.server")

DIR_NAME = "backups"
NAME_PREFIX = "automaton-manager-backup_"
ORIGIN_AUTO = "auto"
ORIGIN_MANUAL = "manual"


class NotABackup(ValueError):
    pass


def BackupsDir(dataDir: Path) -> Path:
    return dataDir / DIR_NAME


def _FileName(when: float, origin: str) -> str:
    stamp = time.strftime("%Y-%m-%d_%H%M%S", time.localtime(when))
    return f"{NAME_PREFIX}{stamp}_{origin}.json"


def _OriginOf(name: str) -> str:
    # the last segment is "auto" or "manual", or "auto-1" when a same-second collision forced a suffix
    stem = name.removesuffix(".json")
    return ORIGIN_AUTO if (stem.rsplit("_", 1)[-1].split("-")[0] == ORIGIN_AUTO) else ORIGIN_MANUAL


def ListBackups(dataDir: Path) -> list[dict]:
    """Newest first: [{name, at, size, origin}]. A file that cannot be stat'd is left out instead of breaking the
    whole list."""
    backups = []
    for path in BackupsDir(dataDir).glob(f"{NAME_PREFIX}*.json"):
        try:
            stat = path.stat()
        except OSError:
            continue
        backups.append((stat.st_mtime_ns, {"name": path.name, "at": stat.st_mtime, "size": stat.st_size,
                                            "origin": _OriginOf(path.name)}))
    backups.sort(key=lambda pair: pair[0], reverse=True)
    return [backup for _ns, backup in backups]


def BackupPath(dataDir: Path, name: str) -> Path:
    """A name from the URL, resolved inside the backups folder; anything that escapes it is refused."""
    root = BackupsDir(dataDir).resolve()
    path = (root / name).resolve()
    if (path.parent != root) or (not path.name.startswith(NAME_PREFIX)) or (path.suffix != ".json"):
        raise NotABackup(name)
    return path


def ReadBackup(dataDir: Path, name: str) -> object:
    text = BackupPath(dataDir, name).read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise NotABackup(f"{name}: {error}") from error


def PruneBackups(dataDir: Path, keep: int) -> int:
    """keep counts scheduled backups only: a manual one was made to be kept."""
    dropped = 0
    autos = [backup for backup in ListBackups(dataDir) if backup["origin"] == ORIGIN_AUTO]
    for backup in autos[max(1, keep):]:
        try:
            (BackupsDir(dataDir) / backup["name"]).unlink()
            dropped += 1
        except OSError as error:
            log.warning("could not prune backup %s: %s", backup["name"], error)
    return dropped


def WriteBackup(context: ServerContext, origin: str) -> str:
    """Every section, every time. Skipping a backup identical to the last one made the list sit unchanged for days,
    which reads as a broken schedule; a few identical files cost nothing next to that doubt."""
    bundle = BackupBundle.Collect(context)
    directory = BackupsDir(context.dataDir)
    directory.mkdir(parents=True, exist_ok=True)
    # the stamp has one-second resolution: a second write in the same second must not replace the first
    name = _FileName(bundle["exportedAt"], origin)
    suffix = 1
    while (directory / name).exists():
        name = _FileName(bundle["exportedAt"], f"{origin}-{suffix}")
        suffix += 1
    WriteTextAtomic(directory / name, json.dumps(bundle, indent=2, ensure_ascii=False) + "\n")
    PruneBackups(context.dataDir, context.config.backupKeep)
    return name

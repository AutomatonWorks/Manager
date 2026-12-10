"""The library's one SQLite file: icon bodies are zlib-compressed in chunks of CHUNK_SIZE, because a single SVG barely
compresses and a whole pack would have to be parsed per request, which a Pi 3 cannot do at picker speed."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

LIBRARY_DIR = "icons"
DB_NAME = "library.db"
CHUNK_SIZE = 64
BUSY_TIMEOUT = 30

SCHEMA = """
CREATE TABLE IF NOT EXISTS packs (prefix TEXT PRIMARY KEY, version TEXT, info TEXT, width INT, height INT);
CREATE TABLE IF NOT EXISTS names (prefix TEXT, name TEXT, pos INT, label TEXT, chunk INT, alias TEXT,
                                  listed INT, PRIMARY KEY (prefix, name)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS chunks (prefix TEXT, n INT, data BLOB, PRIMARY KEY (prefix, n)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT);
"""

_prepared: set[Path] = set()
_prepareLock = threading.Lock()


def LibraryDir(dataDir: Path) -> Path:
    return Path(dataDir) / LIBRARY_DIR


@contextmanager
def Connect(root: Path) -> Iterator[sqlite3.Connection]:
    # Once per process, under a Python lock: switching a new file to WAL takes an exclusive lock that SQLite refuses
    # at once, without waiting on the timeout, if a request races the updater's first connection.
    with _prepareLock:
        if root not in _prepared:
            root.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(root / DB_NAME, timeout=BUSY_TIMEOUT)) as setup:
                setup.execute("PRAGMA journal_mode=WAL")   # readers keep going while a pack is being replaced
                setup.executescript(SCHEMA)
            _prepared.add(root)
    with closing(sqlite3.connect(root / DB_NAME, timeout=BUSY_TIMEOUT)) as db:
        yield db


def GetState(db: sqlite3.Connection, key: str) -> str | None:
    row = db.execute("SELECT value FROM state WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def SetState(db: sqlite3.Connection, key: str, value: str) -> None:
    with db:
        db.execute("INSERT OR REPLACE INTO state VALUES (?, ?)", (key, value))


def StoredVersion(db: sqlite3.Connection, prefix: str) -> str | None:
    row = db.execute("SELECT version FROM packs WHERE prefix = ?", (prefix,)).fetchone()
    return row[0] if row else None

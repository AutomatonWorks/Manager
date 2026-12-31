"""One week of queue reports per PC, with compressed log and screenshot chunks."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
import sqlite3
import tempfile
import time
import zipfile
import zlib
from collections.abc import Iterator
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
from typing import BinaryIO

RETENTION = 7 * 86400
PRUNE_INTERVAL = 3600
CHUNK_SIZE = 192 * 1024
SPOOL_SIZE = 2 * 1024 * 1024
FILE_NAME = re.compile(r"manager\.log|step-[1-9][0-9]*(?:-errors)?\.log|step-[1-9][0-9]*-error-[0-9]+\.jpg")
SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    pc TEXT, run TEXT, started REAL, ended REAL, pinned INTEGER DEFAULT 0, summary TEXT, report BLOB,
    PRIMARY KEY (pc, run)
);
CREATE INDEX IF NOT EXISTS recent ON reports(pc, ended DESC);
CREATE TABLE IF NOT EXISTS chunks (
    pc TEXT, run TEXT, name TEXT, offset INTEGER, size INTEGER, final INTEGER, data BLOB,
    PRIMARY KEY (pc, run, name, offset),
    FOREIGN KEY (pc, run) REFERENCES reports(pc, run) ON DELETE CASCADE
);
PRAGMA user_version=1;
"""
VISIBLE = "ended IS NOT NULL AND (pinned OR ended > ?)"
log = logging.getLogger("automaton_manager.server")


def _Summary(report: dict) -> str:
    summary = {key: report[key] for key in ("runId", "startedAt", "endedAt", "total", "managerVersion", "source")
               if key in report}
    summary["steps"] = [{key: value for key, value in step.items() if key != "request"}
                        for step in report.get("steps", []) if isinstance(step, dict)]
    return json.dumps(summary)


def _Timestamp(value: object) -> bool:
    return isinstance(value, (int, float)) and (0 < value < 1e12)


def _Files(db: sqlite3.Connection, key: tuple[str, str]) -> list[dict]:
    rows = db.execute("SELECT name, offset + size FROM chunks WHERE pc=? AND run=? AND final=1 ORDER BY name", key)
    return [{"name": name, "size": size} for name, size in rows]


def _WriteFile(db: sqlite3.Connection, key: tuple[str, str], name: str, target: BinaryIO) -> None:
    rows = db.execute("SELECT data FROM chunks WHERE pc=? AND run=? AND name=? ORDER BY offset", (*key, name))
    for (chunk,) in rows:
        # SpooledTemporaryFile.writelines checks its memory limit only after consuming the entire iterable.
        content = zlib.decompress(chunk)
        target.write(content)


class RunHistory:
    def __init__(self, dataDir: Path) -> None:
        dataDir.mkdir(parents=True, exist_ok=True)
        self._path = dataDir / "run_history.db"
        with self._Connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)
        self.Prune(time.time())

    @contextmanager
    def _Connect(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self._path, timeout=30)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db

    def Save(self, clientId: str, report: dict) -> None:
        runId, start, end = report.get("runId"), report.get("startedAt"), report.get("endedAt")
        if not isinstance(runId, str) or not runId or not _Timestamp(start):
            return
        if (end is not None) and (not _Timestamp(end) or (end <= time.time() - RETENTION)):
            return
        if not isinstance(report.get("steps", []), list):
            return
        packed = zlib.compress(json.dumps(report).encode())
        with self._Connect() as db:
            # Reconnecting resends the last report. Keep its pin and any files that arrived before the final update.
            db.execute("""INSERT INTO reports (pc,run,started,ended,summary,report) VALUES (?,?,?,?,?,?)
                          ON CONFLICT(pc,run) DO UPDATE SET ended=excluded.ended, summary=excluded.summary,
                          report=excluded.report WHERE reports.ended IS NULL""",
                       (clientId, runId, start, end, _Summary(report), packed))

    def AddChunk(self, clientId: str, message: dict) -> None:
        name, runId = message.get("name"), message.get("runId")
        if not isinstance(name, str) or (len(name) > 128) or not FILE_NAME.fullmatch(name) or not isinstance(runId, str):
            return
        offset, final, encoded = message.get("offset"), message.get("final"), message.get("data")
        if not isinstance(offset, int) or not isinstance(final, bool) or not isinstance(encoded, str):
            return
        if len(encoded) > (CHUNK_SIZE * 4 // 3):
            return
        try:
            data = base64.b64decode(encoded, validate=True)
        except ValueError:
            return
        if not data and not final:
            return
        key = (clientId, runId, name)
        packed = zlib.compress(data)
        with self._Connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM reports WHERE pc=? AND run=?", key[:2]).fetchone():
                return
            last = db.execute("""SELECT offset+size, final FROM chunks WHERE pc=? AND run=? AND name=?
                                 ORDER BY offset DESC LIMIT 1""", key).fetchone()
            if last and last[1]:
                return
            if last and (offset == 0):
                db.execute("DELETE FROM chunks WHERE pc=? AND run=? AND name=?", key)
            elif offset != (last[0] if last else 0):
                return
            db.execute("INSERT INTO chunks VALUES (?,?,?,?,?,?,?)", (*key, offset, len(data), final, packed))

    def Last(self, clientId: str) -> dict | None:
        with self._Connect() as db:
            row = db.execute(f"SELECT report FROM reports WHERE pc=? AND {VISIBLE} ORDER BY ended DESC LIMIT 1",
                             (clientId, time.time() - RETENTION)).fetchone()
        return json.loads(zlib.decompress(row[0])) if row else None

    def List(self, clientId: str) -> list[dict]:
        with self._Connect() as db:
            rows = db.execute(f"SELECT summary,pinned FROM reports WHERE pc=? AND {VISIBLE} ORDER BY ended DESC",
                              (clientId, time.time() - RETENTION))
            return [{**json.loads(summary), "pinned": bool(pinned)} for summary, pinned in rows]

    def Detail(self, clientId: str, runId: str) -> dict | None:
        key = (clientId, runId)
        with self._Connect() as db:
            db.execute("BEGIN")
            row = db.execute(f"SELECT report,pinned FROM reports WHERE pc=? AND run=? AND {VISIBLE}",
                             (*key, time.time() - RETENTION)).fetchone()
            if not row:
                return None
            return {"report": json.loads(zlib.decompress(row[0])), "pinned": bool(row[1]), "files": _Files(db, key)}

    def Pin(self, clientId: str, runId: str, pinned: bool) -> bool:
        with self._Connect() as db:
            result = db.execute(f"UPDATE reports SET pinned=? WHERE pc=? AND run=? AND {VISIBLE}",
                                (pinned, clientId, runId, time.time() - RETENTION))
            return result.rowcount == 1

    def Download(self, clientId: str, runId: str, name: str | None) -> BinaryIO | None:
        key = (clientId, runId)
        with self._Connect() as db:
            db.execute("BEGIN")
            row = db.execute(f"SELECT report FROM reports WHERE pc=? AND run=? AND {VISIBLE}",
                             (*key, time.time() - RETENTION)).fetchone()
            if not row:
                return None
            names = [file["name"] for file in _Files(db, key)]
            if (name is not None) and (name not in names):
                return None
            # A slow download must not hold an SQLite read transaction open.
            with ExitStack() as cleanup:
                output = cleanup.enter_context(tempfile.SpooledTemporaryFile(max_size=SPOOL_SIZE, dir=self._path.parent))
                if name is not None:
                    _WriteFile(db, key, name, output)
                else:
                    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                        archive.writestr("report.json", json.dumps(json.loads(zlib.decompress(row[0])), indent=2))
                        for filename in names:
                            with archive.open(filename, "w", force_zip64=True) as target:
                                _WriteFile(db, key, filename, target)
                output.seek(0)
                cleanup.pop_all()  # The response closes the stream after sending it.
                return output

    def Forget(self, clientId: str) -> None:
        with self._Connect() as db:
            db.execute("DELETE FROM reports WHERE pc=?", (clientId,))

    def Prune(self, now: float) -> None:
        with self._Connect() as db:
            db.execute("DELETE FROM reports WHERE NOT pinned AND coalesce(ended,started)<=?", (now - RETENTION,))

    async def RunCleanup(self) -> None:
        while True:
            await asyncio.sleep(PRUNE_INTERVAL)
            try:
                await asyncio.to_thread(self.Prune, time.time())
            except sqlite3.Error:
                log.exception("Could not prune queue history")

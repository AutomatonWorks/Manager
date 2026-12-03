"""Dashboard sessions in <data>/sessions.json, so a restart or a redeploy keeps everyone logged in. Only a hash of each
token is stored. A session lasts SESSION_DAYS after its last use."""

from __future__ import annotations

import hashlib
import json
import secrets
import threading
import time
from collections.abc import Callable
from pathlib import Path

from automaton_manager.shared.AtomicFile import WriteTextAtomic

FILE_NAME = "sessions.json"
SESSION_DAYS = 30
DAY_SECONDS = 86400
# a use only rewrites the file when the stored one is older than this, not on every request
TOUCH_SECONDS = 3600


def _Digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class SessionStore:
    def __init__(self, dataDir: Path, clock: Callable[[], float] = time.time) -> None:
        self._path = dataDir / FILE_NAME
        self._clock = clock
        self._lock = threading.Lock()

    def _Load(self) -> dict[str, float]:
        if not self._path.is_file():
            return {}
        return json.loads(self._path.read_text(encoding="utf-8"))

    def _Save(self, sessions: dict[str, float]) -> None:
        WriteTextAtomic(self._path, json.dumps(sessions, indent=2) + "\n")

    def _Live(self, sessions: dict[str, float]) -> dict[str, float]:
        cutoff = self._clock() - (SESSION_DAYS * DAY_SECONDS)
        return {digest: lastUsed for digest, lastUsed in sessions.items() if lastUsed > cutoff}

    def Create(self) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            sessions = self._Live(self._Load())
            sessions[_Digest(token)] = self._clock()
            self._Save(sessions)
        return token

    def IsValid(self, token: str) -> bool:
        """True for a live session; using it pushes its expiry back."""
        if token == "":
            return False
        digest = _Digest(token)
        with self._lock:
            sessions = self._Load()
            live = self._Live(sessions)
            if digest not in live:
                if len(live) != len(sessions):
                    self._Save(live)
                return False
            now = self._clock()
            if (now - live[digest]) > TOUCH_SECONDS:
                live[digest] = now
                self._Save(live)
            return True

    def Revoke(self, token: str) -> None:
        with self._lock:
            sessions = self._Load()
            if sessions.pop(_Digest(token), None) is not None:
                self._Save(sessions)

    def RevokeAll(self) -> None:
        with self._lock:
            self._path.unlink(missing_ok=True)

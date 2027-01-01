"""The notifications the browsers may still be showing, by tag, with what each one was about. Kept on disk so one sent
before a restart is still closed once it no longer holds. Each sender has its own file and one thread using it."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from automaton_manager.shared.AtomicFile import WriteTextAtomic

STORE_VERSION = 1

# closes the notifications with these tags; PushSender.Close
type Close = Callable[[list[str]], None]


class ShownPushes:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._shown: dict[str, dict] = self._Load()

    def _Load(self) -> dict[str, dict]:
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if (not isinstance(saved, dict)) or (saved.get("version") != STORE_VERSION):
            return {}
        return saved["shown"]

    def _Save(self) -> None:
        WriteTextAtomic(self._path, json.dumps({"version": STORE_VERSION, "shown": self._shown}, indent=2) + "\n")

    def Add(self, tag: str, about: dict) -> None:
        self._shown[tag] = about
        self._Save()

    def CloseOutdated(self, holds: Callable[[dict], bool], close: Close) -> None:
        """Closes, in one push, every notification whose subject no longer holds."""
        outdated = [tag for tag, about in self._shown.items() if not holds(about)]
        if not outdated:
            return
        for tag in outdated:
            del self._shown[tag]
        self._Save()
        close(outdated)

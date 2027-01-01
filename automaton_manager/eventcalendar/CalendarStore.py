"""The calendar's file, calendar_items.json in the data folder: one JSON object, one lock for every load, change and
save. A missing file is a fresh install; one that cannot be read raises and is never saved over. Every load brings
an older file up to date (AccountMigration); a transaction saves what that changed even when its body changed
nothing."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from automaton_manager.eventcalendar.accounts import AccountMigration
from automaton_manager.eventcalendar.sources.SourceSwitches import SOURCE_NAMES
from automaton_manager.shared.AtomicFile import WriteTextAtomic

FILE_NAME = "calendar_items.json"
STORE_VERSION = AccountMigration.ACCOUNTS_VERSION


class StoreUnreadable(Exception):
    pass


def GameEntry(store: dict, game: str) -> dict:
    """One game's part of the store, created on first use. fetched/api_shift/banner_phases are Ennead's (api_shift is
    the shift items of an old store carry, ennead_offset the region its server times are in), aw_* the
    AutomatonWorks API's. source_status is each source's last fetch outcome ({ok_at, error}), links the user's "Mark as duplicate" pairs
    (ManualLinks)."""
    entry = store["games"].setdefault(game, {})
    entry.setdefault("fetched", 0)
    entry.setdefault("api_shift", 0)
    entry.setdefault("ennead_offset", None)
    entry.setdefault("aw_fetched", 0)
    entry.setdefault("aw_offset", None)
    entry.setdefault("aw_document", None)
    entry.setdefault("challenges", [])
    entry.setdefault("items", {})
    entry.setdefault("links", {})
    for phases, fetched in (("banner_phases", "fetched"), ("aw_banner_phases", "aw_fetched")):
        if phases not in entry:
            # a store from before the phases fetches now: its cards would stay empty until the next poll
            entry[phases] = []
            entry[fetched] = 0
    status = entry.setdefault("source_status", {})
    for source in SOURCE_NAMES:
        status.setdefault(source, {"ok_at": 0, "error": None})
    return entry


class CalendarStore:
    def __init__(self, dataDir: Path, defaultAccounts: Callable[[], dict[str, str]] = dict) -> None:
        self.path = dataDir / FILE_NAME
        # {game: the account older state goes to}, read at every load; see AccountMigration
        self._defaultAccounts = defaultAccounts
        # reentrant: a transaction may call code that opens another one
        self.lock = threading.RLock()

    def Load(self) -> dict:
        store = self._Read()
        AccountMigration.Migrate(store, self._defaultAccounts())
        return store

    def _Read(self) -> dict:
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            text = "{}"
        except (OSError, UnicodeDecodeError) as error:
            raise StoreUnreadable(f"{self.path}: {error}") from error
        try:
            store = json.loads(text)
        except json.JSONDecodeError as error:
            raise StoreUnreadable(f"{self.path}: {error}") from error
        if not isinstance(store, dict):
            raise StoreUnreadable(f"{self.path}: not a JSON object")
        store.setdefault("version", STORE_VERSION)
        store.setdefault("games", {})
        return store

    def Save(self, store: dict) -> None:
        WriteTextAtomic(self.path, json.dumps(store, indent=2, ensure_ascii=False) + "\n")

    @contextmanager
    def Transaction(self) -> Iterator[tuple[dict, Callable[[], None]]]:
        """Load, let the body change it, save once if the body called mark()."""
        with self.lock:
            store = self._Read()
            migrated = AccountMigration.Migrate(store, self._defaultAccounts())
            marks: list[bool] = []
            yield store, lambda: marks.append(True)
            if marks or migrated:
                self.Save(store)

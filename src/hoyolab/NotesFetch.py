"""One notes fetch across every account (the fetch half of Ultra's api/hoyo/notes.py), and the raw debug export.

The result is Ultra's raw shape: {"accounts": n, "cards": {game: card}, "notes": {game: {"data"} | {"error"} |
{"data", "stale": epoch}}, "missing": [games with no account], "uids": {game: uid}}. Each good fetch is cached in
hoyo_notes_cache.json in the data folder (no tokens: notes, cards and the Transformer anchors), so a failed fetch
shows the last good note greyed with its time instead of an error.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from automaton_manager.hoyolab import Transformer
from automaton_manager.hoyolab.AccountStore import AccountForGame
from automaton_manager.hoyolab.HoyolabApi import HoyolabApi
from automaton_manager.hoyolab.NoteClock import FETCHED_AT_KEY
from automaton_manager.shared.AtomicFile import WriteTextAtomic

CACHE_FILE = "hoyo_notes_cache.json"
NO_ACCOUNT = "no HoYoLAB account for this game"


def EmptyResult(accountCount: int = 0) -> dict:
    return {"accounts": accountCount, "cards": {}, "notes": {}, "missing": [], "uids": {}}


def _LoadCache(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


class _Fetcher:
    """One fetch: the result being built and the cache it updates."""

    def __init__(self, api: HoyolabApi, cache: dict, accountCount: int) -> None:
        self.api = api
        self.result = EmptyResult(accountCount)
        self.cacheNotes = cache.setdefault("notes", {})
        self.cacheCards = cache.setdefault("cards", {})
        self.anchors = cache.setdefault(Transformer.ANCHORS_KEY, {})
        # one getGameRecordCard call per account
        self.cardsByUid: dict[str, dict] = {}
        self.dirty = False

    def _Cards(self, game: str, account: dict) -> None:
        ltuid = account.get("ltuid_v2")
        if ltuid not in self.cardsByUid:
            try:
                self.cardsByUid[ltuid] = self.api.RecordCards(account)
            except Exception:
                self.cardsByUid[ltuid] = {}
        if game in self.cardsByUid[ltuid]:
            self.result["cards"][game] = self.cardsByUid[ltuid][game]
            self.cacheCards[game] = self.cardsByUid[ltuid][game]
            self.dirty = True
        elif game in self.cacheCards:
            self.result["cards"][game] = self.cacheCards[game]

    def _Note(self, game: str, uid: str, account: dict) -> None:
        try:
            data = self.api.Note(game, uid, account)
        except Exception as error:
            cached = self.cacheNotes.get(game)
            if cached:
                self.result["notes"][game] = {"data": cached["data"], "stale": cached["time"]}
            else:
                self.result["notes"][game] = {"error": str(error)}
            return
        fetchedAt = time.time()
        data[FETCHED_AT_KEY] = fetchedAt
        if game == "genshin":
            Transformer.Annotate(self.anchors, uid, data)
        self.result["notes"][game] = {"data": data}
        self.cacheNotes[game] = {"data": data, "time": fetchedAt}
        self.dirty = True

    def Game(self, game: str, accounts: list[dict]) -> None:
        picked = AccountForGame(accounts, game)
        if picked is None:
            self.result["missing"].append(game)
            self.result["notes"][game] = {"error": NO_ACCOUNT}
            return
        account, uid = picked
        self.result["uids"][game] = uid
        self._Cards(game, account)
        self._Note(game, uid, account)


def Fetch(dataDir: Path, accounts: list[dict], api: HoyolabApi, games: list[str]) -> dict:
    """Notes and record cards for these games across all accounts, in Ultra's raw result shape."""
    cachePath = dataDir / CACHE_FILE
    cache = _LoadCache(cachePath)
    fetcher = _Fetcher(api, cache, len(accounts))
    for game in games:
        fetcher.Game(game, accounts)
    if fetcher.dirty:
        try:
            WriteTextAtomic(cachePath, json.dumps(cache))
        except OSError:
            pass
    return fetcher.result


def FetchRaw(accounts: list[dict], api: HoyolabApi, games: list[str]) -> dict:
    """Debug export: the UNTOUCHED HoYoLAB response per game, the full {retcode, message, data} envelope. No cache,
    no error swallowing beyond {"error": text} for the game that failed."""
    export: dict = {}
    for game in games:
        picked = AccountForGame(accounts, game)
        if picked is None:
            export[game] = {"error": NO_ACCOUNT}
            continue
        account, uid = picked
        try:
            export[game] = api.RawNote(game, uid, account)
        except Exception as error:
            export[game] = {"error": str(error)}
    return export

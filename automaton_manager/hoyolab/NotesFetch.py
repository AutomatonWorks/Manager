"""One notes fetch over the shown note cards (the fetch half of Ultra's api/hoyo/notes.py), and the raw debug export.

The result: {"accounts": n, "pairs": {cardKey: NotePair.Describe()}, "cards": {cardKey: record card}, "notes":
{cardKey: {"data"} | {"error"} | {"data", "stale": epoch}}}. Each good fetch is cached in hoyo_notes_cache.json in the
data folder (no tokens: notes, record cards and the Transformer anchors, all per card), so a failed fetch shows the
last good note greyed with its time instead of an error.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from automaton_manager.hoyolab import Transformer
from automaton_manager.hoyolab.HoyolabApi import HoyolabApi
from automaton_manager.hoyolab.NoteCards import CardKey, NotePair
from automaton_manager.hoyolab.NoteClock import FETCHED_AT_KEY
from automaton_manager.shared.AtomicFile import WriteTextAtomic

CACHE_FILE = "hoyo_notes_cache.json"


def EmptyResult(accountCount: int = 0) -> dict:
    return {"accounts": accountCount, "pairs": {}, "cards": {}, "notes": {}}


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
        self.fetchedAccounts: set[str] = set()
        self.dirty = False

    def _CacheRecordCards(self, pair: NotePair) -> None:
        """One record-card call answers for every game of the account, hidden cards included (the Cards tab shows
        their level)."""
        self.fetchedAccounts.add(pair.accountId)
        try:
            byGame = self.api.RecordCards(pair.account)
        except Exception:
            return
        uids = pair.account.get("uids") or {}
        for game, card in byGame.items():
            if uids.get(game):
                self.cacheCards[CardKey(game, uids[game])] = card
                self.dirty = True

    def _Cards(self, pair: NotePair) -> None:
        if pair.accountId not in self.fetchedAccounts:
            self._CacheRecordCards(pair)
        if pair.key in self.cacheCards:
            self.result["cards"][pair.key] = self.cacheCards[pair.key]

    def _Note(self, pair: NotePair) -> None:
        try:
            data = self.api.Note(pair.game, pair.uid, pair.account)
        except Exception as error:
            cached = self.cacheNotes.get(pair.key)
            if cached:
                self.result["notes"][pair.key] = {"data": cached["data"], "stale": cached["time"]}
            else:
                self.result["notes"][pair.key] = {"error": str(error)}
            return
        fetchedAt = time.time()
        data[FETCHED_AT_KEY] = fetchedAt
        if pair.game == "genshin":
            Transformer.Annotate(self.anchors, pair.uid, data)
        self.result["notes"][pair.key] = {"data": data}
        self.cacheNotes[pair.key] = {"data": data, "time": fetchedAt}
        self.dirty = True

    def Pair(self, pair: NotePair) -> None:
        self.result["pairs"][pair.key] = pair.Describe()
        self._Cards(pair)
        self._Note(pair)


def Fetch(dataDir: Path, pairs: list[NotePair], api: HoyolabApi, accountCount: int) -> dict:
    """Notes and record cards for these cards, in the raw result shape."""
    cachePath = dataDir / CACHE_FILE
    cache = _LoadCache(cachePath)
    fetcher = _Fetcher(api, cache, accountCount)
    for pair in pairs:
        fetcher.Pair(pair)
    if fetcher.dirty:
        try:
            WriteTextAtomic(cachePath, json.dumps(cache))
        except OSError:
            pass
    return fetcher.result


def CachedRecordCards(dataDir: Path) -> dict[str, dict]:
    """{cardKey: record card} as last fetched, for cards that are hidden now as well."""
    return _LoadCache(dataDir / CACHE_FILE).get("cards", {})


def FetchRaw(pairs: list[NotePair], api: HoyolabApi) -> dict:
    """Debug export: the UNTOUCHED HoYoLAB response per card, the full {retcode, message, data} envelope. No cache,
    no error swallowing beyond {"error": text} for the card that failed."""
    export: dict = {}
    for pair in pairs:
        try:
            export[pair.key] = api.RawNote(pair.game, pair.uid, pair.account)
        except Exception as error:
            export[pair.key] = {"error": str(error)}
    return export

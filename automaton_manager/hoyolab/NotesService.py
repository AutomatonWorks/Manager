"""The HoYoLAB notes as the server uses them (the notes half of Ultra's manager/poller.py and its NotesCache): the
accounts, the last result, one refresh cycle at a time, and the escalation pushes.

A cycle fetches the note cards that show or notify (hoyolab.NoteCards: one per account and game the client allows) of
the games enabled on the dashboard, less the muted ones (a muted game is not fetched, shown nor pushed). It keeps
polling with no browser or client connected: this is what sends notifications while the gaming PCs are off. Run by RunPoller from the app's lifespan.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path

from automaton_manager.alerts import Thresholds
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.hoyolab import NotesFetch
from automaton_manager.hoyolab.AccountStore import AccountStore
from automaton_manager.hoyolab.HoyolabApi import HoyolabApi
from automaton_manager.hoyolab.NoteCards import AllowedPairs, IsNotified, NotePair, OnlyCards, ShownPairs
from automaton_manager.hoyolab.NoteEscalations import EscalationWatch
from automaton_manager.server.ServerConfig import MIN_POLL_SECONDS, ServerConfig
from automaton_manager.webpush.ShownPushes import Close, ShownPushes

log = logging.getLogger("automaton_manager.notes")

# (title, body, tag) -> how many browsers took it; webpush.PushSender.Notify
type Notify = Callable[[str, str, str], int]

SHOWN_FILE = "shown_notes.json"


class NotesService:
    def __init__(self, dataDir: Path, config: ServerConfig, api: HoyolabApi, notify: Notify,
                 close: Close) -> None:
        self._dataDir = dataDir
        self.config = config
        self.accounts = AccountStore(dataDir)
        self.api = api
        self._notify = notify
        self._close = close
        self._watch = EscalationWatch()
        self._shown = ShownPushes(dataDir / SHOWN_FILE)
        self._stateLock = threading.Lock()
        self._result: dict = NotesFetch.EmptyResult()
        self._shownKeys: set[str] = set()
        # epoch of the last good cycle, 0 = never
        self._updated = 0.0
        self._lastError = ""
        # one cycle at a time: overlapping cycles finished out of order and re-pushed escalations
        self._refreshLock = threading.Lock()
        self._cyclesStarted = 0
        self._lastCycle: tuple[int, dict | None] = (0, None)

    def Snapshot(self) -> tuple[dict, float, str]:
        """The shown cards of the last result, when it was fetched, and the last error."""
        with self._stateLock:
            return OnlyCards(self._result, self._shownKeys), self._updated, self._lastError

    def PolledResult(self) -> dict:
        """The last result whole, with the cards that only notify."""
        with self._stateLock:
            return self._result

    def SetError(self, message: str) -> None:
        with self._stateLock:
            self._lastError = message

    def _Store(self, result: dict, shownKeys: set[str]) -> None:
        with self._stateLock:
            self._result = result
            self._shownKeys = shownKeys
            self._updated = time.time()
            self._lastError = ""

    def Labels(self) -> dict[str, str]:
        return {game: entry["label"] for game, entry in self.config.games.items()}

    def EffectiveThresholds(self) -> dict:
        return Thresholds.Effective(self.config.thresholds)

    def PolledPairs(self, accounts: list[dict]) -> list[NotePair]:
        games = set(Games.VisibleGames(self.config.games)) - set(self.config.mutedGames)
        allowed = AllowedPairs(accounts)
        wanted = self._ShownKeys(allowed) | self._NotifiedKeys(allowed)
        return [pair for pair in allowed if (pair.game in games) and (pair.key in wanted)]

    def _ShownKeys(self, allowed: list[NotePair]) -> set[str]:
        return {pair.key for pair in ShownPairs(allowed, self.config.notesCards)}

    def _NotifiedKeys(self, allowed: list[NotePair]) -> set[str]:
        notified = IsNotified(allowed, self.config.notesCards, self.config.notesNotify)
        return {key for key, notify in notified.items() if notify}

    def RefreshOnce(self) -> dict:
        """One poll cycle, returning the raw result. Callers queued behind a cycle share the next one, never one that
        started before they asked."""
        askedAfter = self._cyclesStarted
        with self._refreshLock:
            number, result = self._lastCycle
            if number > askedAfter:
                return result
            self._cyclesStarted += 1
            number = self._cyclesStarted
            result = self._RefreshLocked()
            self._lastCycle = (number, result)
            return result

    def _RefreshLocked(self) -> dict:
        accounts = self.accounts.Load()
        pairs = self.PolledPairs(accounts)
        if pairs:
            result = NotesFetch.Fetch(self._dataDir, pairs, self.api, len(accounts))
        else:
            result = NotesFetch.EmptyResult(len(accounts))
        # read after the fetch: Manage can switch a card while its HoYoLAB request is in flight
        allowed = AllowedPairs(self.accounts.Load())
        self._Store(result, self._ShownKeys(allowed))
        notified = self._NotifiedKeys(allowed)
        escalations = self._watch.Check(result, self.config.notesHidden, self.EffectiveThresholds())
        for key, messages in escalations.items():
            if key in notified:
                title = self._PushTitle(result["pairs"], key)
                standing = self._watch.Standing(key) or {}
                for label, message in messages.items():
                    tag = f"note:{key}:{label}"
                    if self._Push(title, message, tag):
                        self._shown.Add(tag, {"key": key, "label": label, "rank": standing[label]})
        self._CloseOutdated()
        return result

    def _CloseOutdated(self) -> None:
        try:
            self._shown.CloseOutdated(self._StillHolds, self._close)
        except Exception as error:
            log.warning("closing outdated notifications failed: %s", error)

    def _StillHolds(self, about: dict) -> bool:
        """False once the line stands below what was pushed. A card with no reading yet keeps its notifications."""
        standing = self._watch.Standing(about["key"])
        return (standing is None) or (standing.get(about["label"], 0) >= about["rank"])

    def _PushTitle(self, pairs: dict, key: str) -> str:
        """"<Game> notice", with the account's name when that game polls more than one."""
        pair = pairs[key]
        label = self.Labels().get(pair["game"], pair["game"])
        if sum(1 for other in pairs.values() if other["game"] == pair["game"]) > 1:
            return f"{label} ({pair['accountName']}) notice"
        return f"{label} notice"

    def _Push(self, title: str, body: str, tag: str) -> bool:
        try:
            sent = self._notify(title, body, tag)
        except Exception as error:
            log.warning("webpush send failed: %s", error)
            return False
        if sent:
            log.info("webpush sent to %d subscriber(s): %s", sent, body)
        return sent > 0

    def RawExport(self) -> dict:
        """Debug export: the untouched HoYoLAB response per polled card."""
        return NotesFetch.FetchRaw(self.PolledPairs(self.accounts.Load()), self.api)


async def RunCycle(service: NotesService) -> None:
    """One poll cycle off the event loop; a failure is kept for the dashboard, never raised."""
    try:
        result = await asyncio.to_thread(service.RefreshOnce)
        log.debug("notes refreshed: %d card(s), %d account(s)", len(result.get("notes", {})),
                  result.get("accounts", 0))
    except Exception as error:
        service.SetError(f"{type(error).__name__}: {error}")
        log.warning("notes refresh failed: %s", error)


async def RunPoller(service: NotesService) -> None:
    while True:
        await RunCycle(service)
        # read each cycle, so a change in Settings applies without a restart
        await asyncio.sleep(max(MIN_POLL_SECONDS, int(service.config.managerPollInterval)))

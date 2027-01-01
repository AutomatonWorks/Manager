"""The calendar as the server uses it: the store, its sources and the game settings behind one object, shared by the
routes and the background poller."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

from automaton_manager.alerts import Thresholds
from automaton_manager.eventcalendar.accounts import AccountRegions
from automaton_manager.eventcalendar.accounts.CalendarAccounts import AccountTracking, NoAccounts
from automaton_manager.eventcalendar.CalendarStore import CalendarStore, GameEntry
from automaton_manager.eventcalendar.items import ManualLinks
from automaton_manager.eventcalendar.items.ItemEdits import PopDueReminders
from automaton_manager.eventcalendar.items.ItemShape import CATEGORIES, CATEGORY_LABELS, PruneExpired
from automaton_manager.eventcalendar.items.ItemVisibility import Verdict, VerdictFor
from automaton_manager.eventcalendar.items.Rendering import ItemsFor
from automaton_manager.eventcalendar.sources import BannerCards, CalendarRefresh, Games, SourceSwitches
from automaton_manager.eventcalendar.sources.SourceFetch import CalendarSources
from automaton_manager.eventcalendar.timing import CalendarRules, SourceReset
from automaton_manager.eventcalendar.timing.ChallengeCadence import DEFAULT_CHALLENGE_CADENCE_DAYS
from automaton_manager.webpush.ShownPushes import ShownPushes

SHOWN_REMINDERS_FILE = "shown_reminders.json"


class CalendarService:
    def __init__(self, dataDir: Path, gameSettings: dict[str, dict], saveSettings: Callable[[], None],
                 sources: CalendarSources, clock: Callable[[], float] = time.time,
                 thresholdOverrides: dict | None = None, sourceSwitches: dict[str, bool] | None = None,
                 pollHours: Callable[[], float] = lambda: CalendarRefresh.DEFAULT_POLL_HOURS,
                 tracking: Callable[[], AccountTracking] = NoAccounts) -> None:
        # read on every use: the accounts the clients allow and the ones the user tracks change while it runs
        self.Tracking = tracking
        self.store = CalendarStore(dataDir, lambda: self.Tracking().Defaults())
        self.shownReminders = ShownPushes(dataDir / SHOWN_REMINDERS_FILE)
        # read on every refresh, so a change in Settings applies without a restart
        self._pollHours = pollHours
        # the live "games" of server.json: a region SyncRegions sets is seen at once
        self.gameSettings = gameSettings
        self._saveSettings = saveSettings
        self._sources = sources
        self._clock = clock
        # the live "thresholds" of server.json (only what the user changed), edited in place by the routes
        self.thresholdOverrides = {} if (thresholdOverrides is None) else thresholdOverrides
        # the live "calendarSources" of server.json, edited in place by SetSource
        self.sourceSwitches = SourceSwitches.DefaultSources() if (sourceSwitches is None) else sourceSwitches

    def Now(self) -> float:
        return self._clock()

    def Edit[Result](self, change: Callable[[dict], Result]) -> Result:
        """Run one change on the store under its lock and save it."""
        with self.store.Transaction() as (data, mark):
            result = change(data)
            mark()
        return result

    def Refresh(self, force: bool = False, now: float | None = None) -> None:
        # before the fetch: a new account's server places what this fetch brings
        self.SyncRegions()
        CalendarRefresh.Refresh(self.store, self._sources, self.gameSettings, self.sourceSwitches,
                                self._clock() if (now is None) else now, force, self._pollHours())

    def Tick(self, now: float | None = None) -> list[tuple[str, str]]:
        """One poller cycle: refresh what is due, prune, and turn reminders that came due into due ones. Returns the
        (key, account) of the reminders that just came due."""
        now = self._clock() if (now is None) else now
        self.Refresh(now=now)
        tracked = self.Tracking().TrackedByGame()
        with self.store.Transaction() as (data, mark):
            pruned = PruneExpired(data, now, tracked)
            popped, changed = PopDueReminders(data, now)
            dropped = ManualLinks.DropDangling(data)
            if pruned or changed or dropped:
                mark()
        return popped

    def SetRegion(self, game: str, region: str) -> None:
        self.gameSettings[game]["region"] = region
        self._saveSettings()
        with self.store.Transaction() as (data, mark):
            if CalendarRefresh.ApplyRegions(data, self.gameSettings):
                mark()

    def SyncRegions(self) -> None:
        """Each game's region follows its tracked account's server (AccountRegions)."""
        tracking = self.Tracking()
        for game in Games.GAME_KEYS:
            region = AccountRegions.RegionFor(game, tracking)
            if (region is not None) and (region != self.gameSettings[game]["region"]):
                self.SetRegion(game, region)

    def SetGameLayout(self, layout: list[tuple[str, bool]]) -> None:
        Games.SetOrderAndEnabled(self.gameSettings, layout)
        self._saveSettings()

    def _GameInfo(self, data: dict, game: str, cadence: dict[str, float]) -> dict:
        entry = GameEntry(data, game)
        settings = self.gameSettings[game]
        return {"key": game, "label": settings["label"], "short_label": Games.GAME_SHORT_LABELS[game],
                "order": settings["order"], "region": settings["region"], "enabled": settings["enabled"],
                "reset_utc_offset_hours": Games.RegionOffsetHours(self.gameSettings, game),
                "ennead_fetched": entry["fetched"], "aw_fetched": entry["aw_fetched"],
                "aw_document": entry["aw_document"], "challenge_cadence_days": cadence,
                "default_challenge_cadence_days": DEFAULT_CHALLENGE_CADENCE_DAYS,
                "event_thresholds": Thresholds.Effective(self.thresholdOverrides)[game]["events"]}

    def GameList(self) -> list[dict]:
        with self.store.Transaction() as (data, _mark):
            cadence = CalendarRefresh.CadenceByGame(data)
            return [self._GameInfo(data, game, cadence[game]) for game in Games.OrderedGames(self.gameSettings)]

    def Payload(self, now: float | None = None) -> dict:
        now = self._clock() if (now is None) else now
        games = Games.VisibleGames(self.gameSettings)
        tzByGame = {game: Games.ServerTimezone(self.gameSettings, game) for game in games}
        table = Thresholds.Effective(self.thresholdOverrides)
        tracking = self.Tracking()
        with self.store.Transaction() as (data, _mark):
            items = ItemsFor(data, games, now, {game: table[game]["events"] for game in games}, tzByGame,
                             tracking.TrackedByGame(), self.VerdictIn(data))
            banners = {game: BannerCards.CardFor(GameEntry(data, game), self.sourceSwitches, now) for game in games}
            cadence = CalendarRefresh.CadenceByGame(data)
            gameInfo = [self._GameInfo(data, game, cadence[game]) for game in games]
        return {
            "now": int(now),
            "games": gameInfo,
            "categories": list(CATEGORIES),
            "category_labels": CATEGORY_LABELS,
            "items": items,
            # {game: [{id, name, nickname}]}: the accounts each card has a section for, in account order
            "accounts": {game: [account.Describe() for account in tracking.Tracked(game)] for game in games},
            # the Tracking filter: one account's id, "" for every account
            "tracking": tracking.filter,
            # a shown game has more than one account: account filters, Manage, headings and the tour show only then
            "multi_account": tracking.SeveralForAGame(games),
            # null, not missing, for a game with nothing running or announced: the web keeps a card for it
            "banners": {game: ({**banners[game], "red_h": table[game]["banner"]["red_h"],
                                "amber_h": table[game]["banner"]["amber_h"]} if banners[game] else None)
                        for game in games},
        }

    def OpenCounts(self, now: float | None = None) -> dict[str, dict[str, int]]:
        """{game: {account: open items}} for every account a client allows for a visible game, tracked or not: the
        rows its section of the card would show (not done, soon, not ended, not hidden)."""
        now = self._clock() if (now is None) else now
        games = Games.VisibleGames(self.gameSettings)
        tzByGame = {game: Games.ServerTimezone(self.gameSettings, game) for game in games}
        table = Thresholds.Effective(self.thresholdOverrides)
        allowed = {game: [account.id for account in accounts] for game, accounts in self.Tracking().allowed.items()}
        with self.store.Transaction() as (data, _mark):
            rows = ItemsFor(data, games, now, {game: table[game]["events"] for game in games}, tzByGame, allowed,
                            self.VerdictIn(data))
        counts: dict[str, dict[str, int]] = {game: dict.fromkeys(allowed.get(game, []), 0) for game in games}
        for game in games:
            for row in rows[game]:
                if (not row["done"]) and row["soon"] and (row["end_time"] >= now) and (not row["hidden"]):
                    counts[game][row["account"]] += 1
        return counts

    def RawEnnead(self) -> dict:
        return self._rawExport(self._sources.fetchEnnead)

    def RawAutomatonWorks(self) -> dict:
        return self._rawExport(self._sources.fetchAutomatonWorks)

    def _rawExport(self, fetch) -> dict:
        """Debug export: {game: the source's raw payload, or {"error": text}} for each visible game, fetched now and
        never parsed or stored."""
        export: dict = {}
        for game in Games.VisibleGames(self.gameSettings):
            try:
                export[game] = fetch(game)
            except Exception as error:
                export[game] = {"error": str(error)}
        return export

    def VerdictIn(self, data: dict) -> Verdict:
        """What the source switches and the filter rules make of each item of this store snapshot."""
        return VerdictFor(self.sourceSwitches, CalendarRules.Rules(data))

    def ClearSources(self, game: str) -> int:
        """Delete the game's source items and fetch both sources again now (SourceReset). How many were deleted."""
        removed = self.Edit(lambda data: SourceReset.ClearSources(data, game))
        self.Refresh()
        return removed

    def SetSource(self, source: str, enabled: bool) -> None:
        SourceSwitches.SetSource(self.sourceSwitches, source, enabled)
        self._saveSettings()

    def SourceReport(self, now: float | None = None) -> dict:
        """{source: {enabled, shown, ok_at, errors}} across every game: shown counts the items the source has on the
        calendar now (not a twin, not hidden by a rule, not switched off), ok_at is its latest successful fetch (null
        if none), errors are [{game, error}] for the games whose last fetch failed."""
        now = self._clock() if (now is None) else now
        games = Games.OrderedGames(self.gameSettings)
        tzByGame = {game: Games.ServerTimezone(self.gameSettings, game) for game in games}
        tracked = self.Tracking().TrackedByGame()
        with self.store.Transaction() as (data, _mark):
            rows = ItemsFor(data, games, now, {}, tzByGame, tracked, self.VerdictIn(data))
            status = {game: GameEntry(data, game)["source_status"] for game in games}
        return {source: _SourceSummary(source, self.sourceSwitches, games, rows, status)
                for source in SourceSwitches.SOURCE_NAMES}


def _SourceSummary(source: str, switches: dict[str, bool], games: list[str], rows: dict[str, list[dict]],
                   status: dict[str, dict]) -> dict:
    origin = SourceSwitches.ORIGIN_OF_SOURCE[source]
    okAt = max(status[game][source]["ok_at"] for game in games)
    return {"enabled": SourceSwitches.IsOn(switches, source),
            "shown": sum(_ShownCount(rows[game], origin) for game in games),
            "ok_at": okAt or None,
            "errors": [{"game": game, "error": status[game][source]["error"]} for game in games
                       if status[game][source]["error"] is not None]}


def _ShownCount(rows: list[dict], origin: str) -> int:
    return len({row["file_key"] for row in rows if (row["origin"] == origin) and not row["hidden"]})

"""One refresh of the calendar's sources: work out what is due under the store lock, fetch with the lock released
(a 15 s timeout per game must not stall every other writer), then merge under the lock again.

Ennead is merged before the AutomatonWorks API, so the API's items are matched against the Ennead items just
stored (see SourceMatcher for who wins a matched pair).
"""

from __future__ import annotations

import logging

from automaton_manager.eventcalendar import EnneadTimes, Games, Merge, SourceSwitches
from automaton_manager.eventcalendar.CalendarStore import CalendarStore, GameEntry
from automaton_manager.eventcalendar.ChallengeCadence import ChallengeCadenceDays
from automaton_manager.eventcalendar.ItemShape import ORIGIN_AUTOMATONWORKS, ORIGIN_ENNEAD
from automaton_manager.eventcalendar.SourceMatcher import DiscrepancyReport, MatchItems
from automaton_manager.eventcalendar.sources import AutomatonWorksApi, Ennead, EnneadBanners
from automaton_manager.eventcalendar.sources.SourceFetch import CalendarSources
from automaton_manager.eventcalendar.SourceSwitches import SOURCE_AUTOMATONWORKS, SOURCE_ENNEAD

log = logging.getLogger("automaton_manager.calendar")

# how often the sources are fetched unless server.json says otherwise (calendarPollHours)
DEFAULT_POLL_HOURS = 6
MIN_POLL_HOURS = 1
MAX_POLL_HOURS = 168
RETRY_SECONDS = 600
HOUR = 3600


def _IsDue(lastFetched: float, now: float, force: bool, pollHours: float) -> bool:
    return force or ((now - lastFetched) >= (pollHours * HOUR))


def _RetrySoon(now: float, pollHours: float) -> float:
    """A fetched time that makes the next poll retry in RETRY_SECONDS instead of waiting pollHours."""
    return now - (pollHours * HOUR) + RETRY_SECONDS


def _TryFetch(fetch, source: str, game: str) -> tuple[object | None, str | None]:
    """(payload, None) or (None, the reason it failed)."""
    try:
        return fetch(game), None
    except Exception as error:
        log.warning("%s calendar fetch for %s failed, retrying in %d min: %s", source, game, RETRY_SECONDS // 60,
                    error)
        return None, str(error) or type(error).__name__


def _SetStatus(data: dict, game: str, source: str, now: float, error: str | None) -> None:
    """A success records when; a failure records why and keeps the last success's time."""
    status = GameEntry(data, game)["source_status"][source]
    if error is None:
        status["ok_at"] = now
    status["error"] = error


def ApplyRegions(data: dict, settings: dict[str, dict]) -> bool:
    changes = [Merge.ApplyRegion(data, game, settings) for game in Games.GAME_KEYS]
    return any(changes)


def _MergeEnnead(data: dict, game: str, payload: object, settings: dict[str, dict], now: float,
                 pollHours: float) -> None:
    entry = GameEntry(data, game)
    try:
        items = Ennead.ParseItems(game, payload)
        banners = EnneadBanners.ParseBanners(game, payload, now)
        challenges = Ennead.ParseChallenges(payload)
    except Exception as error:
        log.warning("Ennead sent %s a calendar it cannot read, retrying in %d min: %s", game, RETRY_SECONDS // 60,
                    error)
        entry["fetched"] = _RetrySoon(now, pollHours)
        _SetStatus(data, game, SOURCE_ENNEAD, now, f"unreadable calendar: {error}")
        return
    accountOffset = EnneadTimes.AccountOffsetHours(challenges)
    playerOffset = Games.RegionOffsetHours(settings, game)
    boundaries = EnneadTimes.PatchBoundaries(entry)
    for item in items:
        item["server_fields"] = EnneadTimes.PlaceTimes(item, boundaries, accountOffset, playerOffset)
    shift = EnneadTimes.ShiftSeconds(accountOffset, playerOffset)
    Merge.ShiftBanners(banners, shift)
    Merge.UpsertFromSource(data, game, items, ORIGIN_ENNEAD, now)
    entry["banners"] = banners
    entry["api_shift"] = shift
    entry["challenges"] = challenges
    entry["fetched"] = now
    _SetStatus(data, game, SOURCE_ENNEAD, now, None)


def _StoredEnneadItems(entry: dict) -> list[dict]:
    return [item for item in entry["items"].values()
            if (item.get("origin") == ORIGIN_ENNEAD) and item.get("start_time") and item.get("end_time")]


def _MarkSuperseded(entry: dict, apiItems: list[dict], supersededBy: dict[str, str]) -> None:
    for apiItem in apiItems:
        stored = entry["items"].get(apiItem["key"])
        if (stored is not None) and (not stored.get("user_edited")):
            stored["superseded_by"] = supersededBy.get(apiItem["key"])


def _MergeAutomatonWorks(data: dict, game: str, document: object, settings: dict[str, dict], now: float) -> None:
    entry = GameEntry(data, game)
    offset = Games.RegionOffsetHours(settings, game)
    try:
        items = AutomatonWorksApi.ParseDocument(game, document, offset)
    except AutomatonWorksApi.UnsupportedDocument as error:
        log.warning("AutomatonWorks API document for %s refused: %s", game, error)
        entry["aw_document"] = {"error": str(error)}
        entry["aw_fetched"] = now
        _SetStatus(data, game, SOURCE_AUTOMATONWORKS, now, f"document refused: {error}")
        return
    enneadItems = _StoredEnneadItems(entry)
    supersededBy = {apiItem["key"]: enneadItem["key"] for enneadItem, apiItem in MatchItems(enneadItems, items)}
    # twins are stored too: with Ennead switched off, they are what shows (Rendering)
    Merge.UpsertFromSource(data, game, items, ORIGIN_AUTOMATONWORKS, now)
    _MarkSuperseded(entry, items, supersededBy)
    entry["aw_offset"] = offset
    entry["discrepancies"] = DiscrepancyReport(enneadItems, items, now)
    entry["aw_document"] = {field: document.get(field) for field in ("version", "revision", "updated_at")}
    entry["aw_fetched"] = now
    _SetStatus(data, game, SOURCE_AUTOMATONWORKS, now, None)


def _DueGames(data: dict, switches: dict[str, bool], source: str, field: str, now: float, force: bool,
              pollHours: float) -> list[str]:
    """The games whose copy of this source is due; a source switched off is never fetched for any game."""
    if not SourceSwitches.IsOn(switches, source):
        return []
    return [game for game in Games.GAME_KEYS if _IsDue(GameEntry(data, game)[field], now, force, pollHours)]


def _FetchAll(fetch, label: str, games: list[str]) -> dict[str, tuple[object | None, str | None]]:
    return {game: _TryFetch(fetch, label, game) for game in games}


def Refresh(store: CalendarStore, sources: CalendarSources, settings: dict[str, dict], switches: dict[str, bool],
            now: float, force: bool = False, pollHours: float = DEFAULT_POLL_HOURS) -> None:
    with store.Transaction() as (data, mark):
        if ApplyRegions(data, settings):
            mark()
        enneadDue = _DueGames(data, switches, SOURCE_ENNEAD, "fetched", now, force, pollHours)
        awDue = _DueGames(data, switches, SOURCE_AUTOMATONWORKS, "aw_fetched", now, force, pollHours)
    if not (enneadDue or awDue):
        return
    enneadPayloads = _FetchAll(sources.fetchEnnead, "Ennead", enneadDue)
    awDocuments = _FetchAll(sources.fetchAutomatonWorks, "AutomatonWorks API", awDue)
    with store.Transaction() as (data, mark):
        # the region may have changed while the lock was released
        ApplyRegions(data, settings)
        for game, (payload, error) in enneadPayloads.items():
            if error is not None:
                GameEntry(data, game)["fetched"] = _RetrySoon(now, pollHours)
                _SetStatus(data, game, SOURCE_ENNEAD, now, error)
            else:
                _MergeEnnead(data, game, payload, settings, now, pollHours)
        for game, (document, error) in awDocuments.items():
            if error is not None:
                GameEntry(data, game)["aw_fetched"] = _RetrySoon(now, pollHours)
                _SetStatus(data, game, SOURCE_AUTOMATONWORKS, now, error)
            else:
                _MergeAutomatonWorks(data, game, document, settings, now)
        mark()


def CadenceByGame(data: dict) -> dict[str, dict[str, float]]:
    return {game: ChallengeCadenceDays(GameEntry(data, game)["challenges"]) for game in Games.GAME_KEYS}

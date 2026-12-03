"""One refresh of the calendar's sources: work out what is due under the store lock, fetch with the lock released
(a 15 s timeout per game must not stall every other writer), then merge under the lock again.

Ennead is merged before the AutomatonWorks API, so the API's items are matched against the Ennead items just
stored (see SourceMatcher for who wins a matched pair).
"""

from __future__ import annotations

import logging

from automaton_manager.eventcalendar import Games, Merge
from automaton_manager.eventcalendar.CalendarStore import CalendarStore, GameEntry
from automaton_manager.eventcalendar.ChallengeCadence import ChallengeCadenceDays
from automaton_manager.eventcalendar.ItemShape import ORIGIN_AUTOMATONWORKS, ORIGIN_ENNEAD
from automaton_manager.eventcalendar.SourceMatcher import DiscrepancyReport, MatchItems
from automaton_manager.eventcalendar.sources import AutomatonWorksApi, Ennead, EnneadBanners
from automaton_manager.eventcalendar.sources.SourceFetch import CalendarSources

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


def _TryFetch(fetch, source: str, game: str) -> object | None:
    try:
        return fetch(game)
    except Exception as error:
        log.warning("%s calendar fetch for %s failed, retrying in %d min: %s", source, game, RETRY_SECONDS // 60,
                    error)
        return None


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
        return
    shift = Games.EnneadShiftSeconds(settings, game)
    for item in items:
        for field in ("start_time", "end_time"):
            if item[field]:
                item[field] += shift
    Merge.ShiftBanners(banners, shift)
    Merge.UpsertFromSource(data, game, items, ORIGIN_ENNEAD, now)
    entry["banners"] = banners
    entry["challenges"] = challenges
    entry["fetched"] = now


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
        return
    enneadItems = _StoredEnneadItems(entry)
    supersededBy = {apiItem["key"]: enneadItem["key"] for enneadItem, apiItem in MatchItems(enneadItems, items)}
    Merge.UpsertFromSource(data, game, [item for item in items if item["key"] not in supersededBy],
                           ORIGIN_AUTOMATONWORKS, now)
    _MarkSuperseded(entry, items, supersededBy)
    entry["aw_offset"] = offset
    entry["discrepancies"] = DiscrepancyReport(enneadItems, items, now)
    entry["aw_document"] = {field: document.get(field) for field in ("version", "revision", "updated_at")}
    entry["aw_fetched"] = now


def Refresh(store: CalendarStore, sources: CalendarSources, settings: dict[str, dict], now: float,
            force: bool = False, pollHours: float = DEFAULT_POLL_HOURS) -> None:
    with store.Transaction() as (data, mark):
        if ApplyRegions(data, settings):
            mark()
        enneadDue = [game for game in Games.GAME_KEYS if _IsDue(GameEntry(data, game)["fetched"], now, force, pollHours)]
        awDue = [game for game in Games.GAME_KEYS if _IsDue(GameEntry(data, game)["aw_fetched"], now, force, pollHours)]
    if not (enneadDue or awDue):
        return
    enneadPayloads = {game: _TryFetch(sources.fetchEnnead, "Ennead", game) for game in enneadDue}
    awDocuments = {game: _TryFetch(sources.fetchAutomatonWorks, "AutomatonWorks API", game) for game in awDue}
    with store.Transaction() as (data, mark):
        # the region may have changed while the lock was released
        ApplyRegions(data, settings)
        for game, payload in enneadPayloads.items():
            if payload is None:
                GameEntry(data, game)["fetched"] = _RetrySoon(now, pollHours)
            else:
                _MergeEnnead(data, game, payload, settings, now, pollHours)
        for game, document in awDocuments.items():
            if document is None:
                GameEntry(data, game)["aw_fetched"] = _RetrySoon(now, pollHours)
            else:
                _MergeAutomatonWorks(data, game, document, settings, now)
        mark()


def CadenceByGame(data: dict) -> dict[str, dict[str, float]]:
    return {game: ChallengeCadenceDays(GameEntry(data, game)["challenges"]) for game in Games.GAME_KEYS}

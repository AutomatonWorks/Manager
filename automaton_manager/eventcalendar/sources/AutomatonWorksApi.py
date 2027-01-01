"""The AutomatonWorks API (schema 2): one JSON per game scraped from the patch notes, published on GitHub.

Mapping into calendar items:
  - events are events, bar the top-up gift (a reminder); bounties are events with their drop multiplier; the card
    game's items (the tcg list, already titled "TCG: <name>") are events too;
  - banner_phases fill the banner cards (ParsePhases), so banners are left out; so are the store, the battle pass,
    burnout and every new stage but a Notorious Hunt boss, which are not dated things to do;
  - patch, pre-download and maintenance (of the current version and of the upcoming one) are notices;
  - a new Notorious Hunt boss is a notice from the pre-download until a few days into its patch: it warns against
    spending the last runs on the old bosses, and once those days are over it is no longer news.
Each time is {"utc": unix} or {"server": "YYYY-MM-DDTHH:MM"} in the player's server time; the second is converted
with the region's offset and remembered in the item's server_fields, so a later region change can move it.
An id listed twice with different ends is one item, up to the later end.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

from automaton_manager.eventcalendar.sources.Ennead import STYGIAN

URL_TEMPLATE = "https://raw.githubusercontent.com/AutomatonWorks/API/refs/heads/main/{file}-calendar.json"
FILE_KEYS = {"genshin": "gi", "zzz": "zzz", "hsr": "hsr"}
SUPPORTED_SCHEMA = 2
SERVER_TIME_FORMAT = "%Y-%m-%dT%H:%M"
HOUR = 3600

EVENT_LISTS = ("events", "bounties", "tcg")
CHALLENGE_TITLES = (STYGIAN, "Pure Fiction", "Apocalyptic Shadow", "Memory of Chaos")
# ZZZ's cumulative top-up event keeps this name every time it runs
TOP_UP_GIFT = "Filmgoer Thank-You Gift"
NEW_BOSS_STAGE_TYPE = "notorious_hunt"
# where the patch has no pre-download dates: ZZZ opens it about two days before the update
NEW_BOSS_LEAD = 2 * 24 * HOUR
NEW_BOSS_AFTER = 4 * 24 * HOUR


class UnsupportedDocument(ValueError):
    pass


def UrlFor(game: str) -> str:
    return URL_TEMPLATE.format(file=FILE_KEYS[game])


def _Slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def ToUtc(value: object, offsetHours: int) -> tuple[int, bool]:
    """(unix time, whether it was given in server time)."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value, False
    if isinstance(value, dict) and isinstance(value.get("utc"), int):
        return value["utc"], False
    if isinstance(value, dict) and isinstance(value.get("server"), str):
        try:
            local = datetime.strptime(value["server"], SERVER_TIME_FORMAT).replace(tzinfo=UTC)
        except ValueError as error:
            raise UnsupportedDocument(f"bad server time {value['server']!r}") from error
        return int(local.timestamp()) - (offsetHours * HOUR), True
    raise UnsupportedDocument(f"bad time {value!r}")


def _Timed(key: str, category: str, name: str, start: object, end: object, offsetHours: int) -> dict:
    startTime, startIsServer = ToUtc(start, offsetHours)
    endTime, endIsServer = ToUtc(end, offsetHours)
    serverFields = [field for field, isServer in (("start_time", startIsServer), ("end_time", endIsServer))
                    if isServer]
    return {"key": key, "category": category, "name": name, "start_time": startTime, "end_time": endTime,
            "server_fields": serverFields}


def _Category(title: str) -> str:
    # the patch notes list these endgame modes as events (Stygian Onslaught with its Disturbance Outbreak, HSR's
    # "Pure Fiction: <name>" and the like); Ennead files them as challenges
    if title.startswith(CHALLENGE_TITLES):
        return "challenge"
    if title == TOP_UP_GIFT:
        return "reminder"
    return "event"


def _EventItems(game: str, document: dict, offsetHours: int) -> list[dict]:
    items: dict[str, dict] = {}
    for listName in EVENT_LISTS:
        for raw in document.get(listName) or []:
            item = _Timed(f"{game}:aw:{listName}:{raw['id']}", _Category(raw["title"]), raw["title"], raw["start"],
                          raw["end"], offsetHours)
            if listName == "bounties":
                item["multiplier"] = raw.get("multiplier") or 0
            known = items.get(item["key"])
            if (known is None) or (item["end_time"] > known["end_time"]):
                items[item["key"]] = item
    return list(items.values())


def _VersionNotices(game: str, version: str, patch: dict, offsetHours: int) -> list[dict]:
    notices = []
    predownload = patch.get("predownload")
    if predownload:
        notices.append(_Timed(f"{game}:aw:predownload:{version}", "notice", f"Version {version} pre-download",
                              predownload["start"], predownload["end"], offsetHours))
    hours = patch.get("maintenance_hours") or 0
    if hours:
        start, _ = ToUtc(patch["start"], offsetHours)
        notices.append(_Timed(f"{game}:aw:maintenance:{version}", "notice", f"Version {version} maintenance",
                              start, start + (hours * HOUR), offsetHours))
    return notices


def _PatchNotices(game: str, document: dict, offsetHours: int) -> list[dict]:
    version = str(document["version"])
    patch = document["patch"]
    notices = [_Timed(f"{game}:aw:patch:{version}", "notice", f"Version {version}: {document.get('name', '')}",
                      patch["start"], patch["end"], offsetHours)]
    notices += _VersionNotices(game, version, patch, offsetHours)
    upcoming = document.get("upcoming")
    if upcoming:
        notices += _VersionNotices(game, str(upcoming["version"]), upcoming, offsetHours)
    return notices


def _NewBossWarnings(game: str, document: dict, offsetHours: int, now: float) -> list[dict]:
    patch = document["patch"]
    patchStart, _ = ToUtc(patch["start"], offsetHours)
    end = patchStart + NEW_BOSS_AFTER
    if end <= now:
        return []
    predownload = patch.get("predownload")
    start = predownload["start"] if predownload else (patchStart - NEW_BOSS_LEAD)
    return [_Timed(f"{game}:aw:new_stages:{stage['type']}:{_Slug(stage['name'])}", "notice",
                   f"New Notorious Hunt: {stage['name']}", start, end, offsetHours)
            for stage in (document.get("new_stages") or []) if (stage["type"] == NEW_BOSS_STAGE_TYPE)]


def _Phase(raw: dict, offsetHours: int) -> dict:
    phase = {"version": raw["version"], "name": raw["name"], "server_fields": []}
    for field, value in (("start_time", raw["start"]), ("end_time", raw["end"])):
        phase[field], isServer = (None, False) if (value is None) else ToUtc(value, offsetHours)
        if isServer:
            phase["server_fields"].append(field)
    for kind in ("characters", "weapons"):
        phase[kind] = {"five": list(raw[kind]["five"]), "four": list(raw[kind]["four"])}
    return phase


def ParsePhases(document: dict, offsetHours: int) -> list[dict]:
    """The document's banner phases, in BannerCards' shape."""
    try:
        return [_Phase(raw, offsetHours) for raw in document.get("banner_phases") or []]
    except (KeyError, TypeError) as error:
        raise UnsupportedDocument(f"malformed banner phases: {error!r}") from error


def ParseDocument(game: str, document: object, offsetHours: int, now: float) -> list[dict]:
    """The document's calendar items. Raises UnsupportedDocument for an unknown schema, another game's file or a
    malformed entry."""
    if not isinstance(document, dict):
        raise UnsupportedDocument("not a JSON object")
    if document.get("schema") != SUPPORTED_SCHEMA:
        raise UnsupportedDocument(f"unknown schema {document.get('schema')!r}")
    if document.get("game") != FILE_KEYS[game]:
        raise UnsupportedDocument(f"a {document.get('game')!r} file, not {FILE_KEYS[game]!r}")
    try:
        return (_EventItems(game, document, offsetHours) + _PatchNotices(game, document, offsetHours)
                + _NewBossWarnings(game, document, offsetHours, now))
    except (KeyError, TypeError) as error:
        raise UnsupportedDocument(f"malformed document: {error!r}") from error

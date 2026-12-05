"""The three games the calendar knows: label, order, server region, whether the user enabled it and which calendar
sources feed it (SourceSwitches), kept in server.json under "games". Every game starts enabled with both sources on;
only the enabled ones show.

The region is the server the player is on. It gives the daily reset (04:00 server time) and the weekly one (Monday
04:00), converts the AutomatonWorks API's server times to UTC, and sets how far Ennead's times are shifted.
"""

from __future__ import annotations

from datetime import timedelta, timezone

from automaton_manager.eventcalendar.SourceSwitches import BadSource, CheckSources, DefaultSources

GAME_KEYS = ("genshin", "zzz", "hsr")
GAME_LABELS = {"genshin": "Genshin Impact", "zzz": "Zenless Zone Zero", "hsr": "Honkai: Star Rail"}
# for badges and other tight spots
GAME_SHORT_LABELS = {"genshin": "Genshin", "zzz": "ZZZ", "hsr": "HSR"}

# fixed offsets, no daylight saving, the same in all three games
REGION_UTC_OFFSETS = {"america": -5, "europe": 1, "asia": 8, "tw_hk_mo": 8}
REGION_LABELS = {"america": "America", "europe": "Europe", "asia": "Asia", "tw_hk_mo": "TW, HK, MO"}
DEFAULT_REGION = "europe"

# api.ennead.cc anchors every time to the CN server (UTC+8), whatever server the player is on
ENNEAD_REFERENCE_UTC_OFFSET = 8
HOUR = 3600


class BadGameSettings(ValueError):
    pass


def DefaultGameSettings() -> dict[str, dict]:
    return {game: {"label": GAME_LABELS[game], "order": order, "region": DEFAULT_REGION, "enabled": True,
                   "sources": DefaultSources()}
            for order, game in enumerate(GAME_KEYS)}


def NormalizeGameSettings(raw: object) -> dict[str, dict]:
    """The "games" object of server.json with every missing game or field filled from the defaults. A wrong shape
    or an unknown region raises, so a bad file is reported instead of being replaced by the defaults."""
    if not isinstance(raw, dict):
        raise BadGameSettings("games: not an object")
    games = DefaultGameSettings()
    for game, entry in raw.items():
        if game not in games:
            raise BadGameSettings(f"games: unknown game {game!r}")
        if not isinstance(entry, dict):
            raise BadGameSettings(f"games.{game}: not an object")
        games[game].update(entry)
        if isinstance(entry.get("sources"), dict):
            # a switch missing from the file starts on
            games[game]["sources"] = {**DefaultSources(), **entry["sources"]}
        _CheckEntry(game, games[game])
    return games


def _CheckEntry(game: str, entry: dict) -> None:
    if not isinstance(entry["label"], str):
        raise BadGameSettings(f"games.{game}.label: not a string")
    if (not isinstance(entry["order"], int)) or isinstance(entry["order"], bool):
        raise BadGameSettings(f"games.{game}.order: not an integer")
    if entry["region"] not in REGION_UTC_OFFSETS:
        raise BadGameSettings(f"games.{game}.region: unknown region {entry['region']!r}")
    if not isinstance(entry["enabled"], bool):
        raise BadGameSettings(f"games.{game}.enabled: not a boolean")
    try:
        CheckSources(game, entry["sources"])
    except BadSource as error:
        raise BadGameSettings(str(error)) from error


def OrderedGames(settings: dict[str, dict]) -> list[str]:
    return sorted(settings, key=lambda game: (settings[game]["order"], game))


def VisibleGames(settings: dict[str, dict]) -> list[str]:
    """The games the dashboard shows: the enabled ones, in order."""
    return [game for game in OrderedGames(settings) if settings[game]["enabled"]]


def SetOrderAndEnabled(settings: dict[str, dict], layout: list[tuple[str, bool]]) -> None:
    """Applies the Games tab: layout lists every game once, in its new order, with its enabled flag."""
    if sorted(game for game, _enabled in layout) != sorted(settings):
        raise BadGameSettings("the games list must name every game exactly once")
    for order, (game, enabled) in enumerate(layout):
        settings[game]["order"] = order
        settings[game]["enabled"] = enabled


def RegionOffsetHours(settings: dict[str, dict], game: str) -> int:
    return REGION_UTC_OFFSETS[settings[game]["region"]]


def ServerTimezone(settings: dict[str, dict], game: str) -> timezone:
    return timezone(timedelta(hours=RegionOffsetHours(settings, game)))


def EnneadShiftSeconds(settings: dict[str, dict], game: str) -> int:
    """What to add to an Ennead time so it lands on the player's own server reset instead of China's."""
    return (ENNEAD_REFERENCE_UTC_OFFSET - RegionOffsetHours(settings, game)) * HOUR

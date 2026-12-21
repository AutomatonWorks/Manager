"""The server.json parts of a backup: the alert threshold overrides, the games' order / enabled and the
calendar and notes refresh intervals with the run timeouts. A game's region is not backed up: it follows its HoYoLAB
account (AccountRegions). What a bundle holds is held to the same limits the settings routes enforce; anything
outside them is skipped with a warning instead of refusing the whole restore (Ultra's sanitize_thresholds and
sanitize_prefs).
"""

from __future__ import annotations

from automaton_manager.alerts import Thresholds
from automaton_manager.backups.BundleFormat import IsInt, IsNumber
from automaton_manager.eventcalendar.sources import CalendarRefresh, Games
from automaton_manager.server.ServerConfig import MIN_POLL_SECONDS
from automaton_manager.server.ServerContext import ServerContext
from automaton_manager.shared import RunTimeouts

GAME_FIELDS = ("order", "enabled")
# Ultra's export and older bundles carry the region; the account sets it now, so it is dropped without a warning
DROPPED_GAME_FIELDS = ("region",)


def CollectThresholds(context: ServerContext) -> dict:
    return {"thresholds": {game: {line: dict(values) for line, values in lines.items()}
                           for game, lines in context.config.thresholds.items()}}


def _ValidThreshold(game: str, line: str, field: str, value: object) -> bool:
    defaults = Thresholds.DEFAULT_THRESHOLDS.get(game, {}).get(line, {})
    if (field not in defaults) or (field not in Thresholds.FIELD_RANGES) or not IsNumber(value):
        return False
    if (field in Thresholds.INTEGER_FIELDS) and (value != int(value)):
        return False
    low, high = Thresholds.FIELD_RANGES[field]
    return low <= value <= high


def _SanitizedThresholds(submitted: dict) -> tuple[dict, int]:
    """(the valid overrides, how many entries were skipped)"""
    kept: dict[str, dict] = {}
    skipped = 0
    for game, lines in submitted.items():
        if not isinstance(lines, dict):
            skipped += 1
            continue
        for line, values in lines.items():
            if not isinstance(values, dict):
                skipped += 1
                continue
            for field, value in values.items():
                if _ValidThreshold(game, line, field, value):
                    kept.setdefault(game, {}).setdefault(line, {})[field] = value
                else:
                    skipped += 1
    return Thresholds.Overrides(kept), skipped


def ApplyThresholds(context: ServerContext, section: dict, dryRun: bool) -> tuple[dict, list[str]]:
    overrides, skipped = _SanitizedThresholds(section.get("thresholds") or {})
    warnings = [f"{skipped} alert threshold(s) skipped: unknown line or field, or a value out of range"] if skipped else []
    if not dryRun:
        # in place: the calendar holds this same dict
        context.config.thresholds.clear()
        context.config.thresholds.update(overrides)
        context.config.Save(context.dataDir)
    return {"set": sum(len(values) for lines in overrides.values() for values in lines.values())}, warnings


def CollectGames(context: ServerContext) -> dict:
    return {"games": {game: {field: entry[field] for field in GAME_FIELDS}
                      for game, entry in context.config.games.items()}}


def _ValidGameField(field: str, value: object) -> bool:
    if field == "order":
        return IsInt(value)
    return (field == "enabled") and isinstance(value, bool)


def _SanitizedGames(submitted: dict) -> tuple[dict[str, dict], list[str]]:
    games: dict[str, dict] = {}
    warnings: list[str] = []
    for game, entry in submitted.items():
        if (game not in Games.GAME_KEYS) or not isinstance(entry, dict):
            warnings.append(f"game {game!r} skipped: not a game this manager knows")
            continue
        games[game] = {field: value for field, value in entry.items() if _ValidGameField(field, value)}
        bad = sorted(field for field in entry if (field not in games[game]) and (field not in DROPPED_GAME_FIELDS))
        if bad:
            warnings.append(f"game {game!r}: {', '.join(bad)} skipped, not a valid value")
    return games, warnings


def ApplyGames(context: ServerContext, section: dict, dryRun: bool) -> tuple[dict, list[str]]:
    games, warnings = _SanitizedGames(section.get("games") or {})
    if not dryRun:
        current = context.config.games
        merged = {game: {**current[game], **games.get(game, {})} for game in current}
        layout = [(game, merged[game]["enabled"]) for game in Games.OrderedGames(merged)]
        calendar = context.calendar
        calendar.SetGameLayout(layout)
    return {"set": len(games)}, warnings


def CollectPrefs(context: ServerContext) -> dict:
    return {"calendarPollHours": context.config.calendarPollHours,
            "managerPollInterval": context.config.managerPollInterval,
            "launchTimeout": context.config.launchTimeout, "stallTimeout": context.config.stallTimeout}


def ClampPollHours(hours: float) -> float:
    return max(CalendarRefresh.MIN_POLL_HOURS, min(CalendarRefresh.MAX_POLL_HOURS, hours))


def _SanitizedPrefs(section: dict) -> tuple[dict, list[str]]:
    """The present prefs the settings routes would accept, with their limits applied."""
    prefs: dict = {}
    warnings: list[str] = []
    for field in ("calendarPollHours", "managerPollInterval", *RunTimeouts.FIELDS):
        if field not in section:
            continue
        value = section[field]
        if (field == "calendarPollHours") and IsNumber(value):
            prefs[field] = ClampPollHours(value)
        elif (field == "managerPollInterval") and IsInt(value):
            prefs[field] = max(MIN_POLL_SECONDS, value)
        elif (field in RunTimeouts.FIELDS) and IsInt(value) and (0 <= value <= RunTimeouts.MAX_SECONDS):
            prefs[field] = value
        else:
            warnings.append(f"pref {field!r} skipped: {value!r} is not a valid value")
    return prefs, warnings


def ApplyPrefs(context: ServerContext, section: dict, dryRun: bool) -> tuple[dict, list[str]]:
    prefs, warnings = _SanitizedPrefs(section)
    if prefs and (not dryRun):
        for field, value in prefs.items():
            setattr(context.config, field, value)
        context.config.Save(context.dataDir)
    return {"set": len(prefs)}, warnings

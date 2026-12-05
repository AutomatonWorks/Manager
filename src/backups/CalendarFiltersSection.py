"""The calendar filters' part of a backup: the source switches of every game (server.json), the filter rules and the
"Same as..." links (calendar store). A restore replaces all three: a switch missing from the bundle is on, a rule or
link missing from it is gone. What does not pass the checks the routes apply is skipped with a warning.
"""

from __future__ import annotations

from automaton_manager.eventcalendar import CalendarRules, Games, SourceSwitches
from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.CalendarStore import GameEntry
from automaton_manager.eventcalendar.ItemShape import GameOfKey


def Collect(calendar: CalendarService) -> dict:
    with calendar.store.Transaction() as (data, _mark):
        rules = [dict(rule) for rule in CalendarRules.Rules(data)]
        links = {game: dict(GameEntry(data, game)["links"]) for game in Games.GAME_KEYS}
    sources = {game: {source: SourceSwitches.IsOn(calendar.gameSettings, game, source)
                      for source in SourceSwitches.SOURCE_NAMES} for game in Games.GAME_KEYS}
    return {"sources": sources, "rules": rules, "links": links}


def _SanitizedSources(submitted: object) -> tuple[dict[str, dict[str, bool]], int]:
    """(every game's switches, how many entries were skipped)"""
    sources = {game: SourceSwitches.DefaultSources() for game in Games.GAME_KEYS}
    if not isinstance(submitted, dict):
        return sources, 0 if (submitted is None) else 1
    skipped = 0
    for game, switches in submitted.items():
        if (game not in sources) or not isinstance(switches, dict):
            skipped += 1
            continue
        for source, enabled in switches.items():
            if (source in SourceSwitches.SOURCE_NAMES) and isinstance(enabled, bool):
                sources[game][source] = enabled
            else:
                skipped += 1
    return sources, skipped


def _ValidRule(rule: object) -> bool:
    if (not isinstance(rule, dict)) or any(field not in rule for field in CalendarRules.RULE_FIELDS):
        return False
    try:
        CalendarRules.CheckRule(rule)
    except CalendarRules.BadRule:
        return False
    return True


def _SanitizedRules(submitted: object) -> tuple[list[dict], int]:
    raw = submitted if isinstance(submitted, list) else []
    rules: list[dict] = []
    seen: set[str] = set()
    for rule in raw:
        if _ValidRule(rule) and (rule["id"] not in seen):
            seen.add(rule["id"])
            rules.append({field: rule[field] for field in CalendarRules.RULE_FIELDS})
    return rules, len(raw) - len(rules)


def _LinkFits(data: dict, game: str, apiKey: object, enneadKey: object) -> bool:
    if (not isinstance(apiKey, str)) or (not isinstance(enneadKey, str)):
        return False
    if (GameOfKey(apiKey) != game) or (GameOfKey(enneadKey) != game):
        return False
    items = GameEntry(data, game)["items"]
    return (apiKey in items) and (enneadKey in items)


def _SanitizedLinks(data: dict, submitted: object) -> tuple[dict[str, dict[str, str]], int]:
    """Only links between two items the store holds: a link to an item that is gone would be dropped anyway."""
    links: dict[str, dict[str, str]] = {game: {} for game in Games.GAME_KEYS}
    skipped = 0
    for game, pairs in (submitted if isinstance(submitted, dict) else {}).items():
        if (game not in links) or not isinstance(pairs, dict):
            skipped += 1
            continue
        for apiKey, enneadKey in pairs.items():
            if _LinkFits(data, game, apiKey, enneadKey) and (enneadKey not in links[game].values()):
                links[game][apiKey] = enneadKey
            else:
                skipped += 1
    return links, skipped


def _Warnings(skippedSources: int, skippedRules: int, skippedLinks: int) -> list[str]:
    warnings = []
    if skippedSources:
        warnings.append(f"{skippedSources} calendar source switch(es) skipped: unknown game or source, or not on/off")
    if skippedRules:
        warnings.append(f"{skippedRules} filter rule(s) skipped: missing fields, a bad value or an invalid regex")
    if skippedLinks:
        warnings.append(f"{skippedLinks} 'Same as' link(s) skipped: malformed, or their items are not in the calendar")
    return warnings


def Apply(calendar: CalendarService, section: dict, dryRun: bool) -> tuple[dict, list[str]]:
    sources, skippedSources = _SanitizedSources(section.get("sources"))
    rules, skippedRules = _SanitizedRules(section.get("rules"))
    with calendar.store.Transaction() as (data, mark):
        links, skippedLinks = _SanitizedLinks(data, section.get("links"))
        if not dryRun:
            CalendarRules.Rules(data)[:] = rules
            for game in Games.GAME_KEYS:
                GameEntry(data, game)["links"] = links[game]
            mark()
    if not dryRun:
        for game, switches in sources.items():
            for source, enabled in switches.items():
                calendar.SetSource(game, source, enabled)
    counts = {"off": sum(not enabled for switches in sources.values() for enabled in switches.values()),
              "rules": len(rules), "links": sum(len(pairs) for pairs in links.values())}
    return counts, _Warnings(skippedSources, skippedRules, skippedLinks)

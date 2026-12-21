"""The calendar filters' part of a backup: the source switches (server.json, one per source for every game), the
filter rules and the "Mark as duplicate" links (calendar store). A restore replaces all three: a switch missing from the
bundle is on, a rule or link missing from it is gone. What does not pass the checks the routes apply is skipped with a
warning.
"""

from __future__ import annotations

from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.CalendarStore import GameEntry
from automaton_manager.eventcalendar.items.ItemShape import GameOfKey
from automaton_manager.eventcalendar.sources import Games, SourceSwitches
from automaton_manager.eventcalendar.timing import CalendarRules


def Collect(calendar: CalendarService) -> dict:
    with calendar.store.Transaction() as (data, _mark):
        rules = [dict(rule) for rule in CalendarRules.Rules(data)]
        links = {game: dict(GameEntry(data, game)["links"]) for game in Games.GAME_KEYS}
    sources = {source: SourceSwitches.IsOn(calendar.sourceSwitches, source) for source in SourceSwitches.SOURCE_NAMES}
    return {"sources": sources, "rules": rules, "links": links}


def _SanitizedSources(submitted: object) -> tuple[dict[str, bool], int]:
    """(the switches, how many entries were skipped)"""
    sources = SourceSwitches.DefaultSources()
    if not isinstance(submitted, dict):
        return sources, 0 if (submitted is None) else 1
    skipped = 0
    for source, enabled in submitted.items():
        if (source in SourceSwitches.SOURCE_NAMES) and isinstance(enabled, bool):
            sources[source] = enabled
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
        warnings.append(f"{skippedSources} calendar source switch(es) skipped: unknown source, or not on/off")
    if skippedRules:
        warnings.append(f"{skippedRules} filter rule(s) skipped: missing fields, a bad value or an invalid regex")
    if skippedLinks:
        warnings.append(f"{skippedLinks} duplicate link(s) skipped: malformed, or their items are not in the calendar")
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
        for source, enabled in sources.items():
            calendar.SetSource(source, enabled)
    counts = {"off": sum(not enabled for enabled in sources.values()),
              "rules": len(rules), "links": sum(len(pairs) for pairs in links.values())}
    return counts, _Warnings(skippedSources, skippedRules, skippedLinks)

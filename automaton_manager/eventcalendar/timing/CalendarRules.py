"""The user's filter rules: which calendar items to HIDE (shown nowhere, never notify) or MUTE (shown, never notify).

A rule names a game (or "any"), a source (ennead, automatonworks, user or "any"), a category (or "any"), a title match
and an action. "contains" looks for the rule's text in the item's normalized title (SourceMatcher.NormalizedTitle on
both sides), "regex" runs a case-insensitive Python regex on the raw title.

Rules live in the calendar store's "rules" list and are applied when items are shown or notified, never when they
are stored: editing or deleting a rule takes effect at once and nothing is lost. A rule matching by title catches an
item whichever source brought it, as long as the rule's source allows it.
"""

from __future__ import annotations

import re
from functools import lru_cache

from automaton_manager.eventcalendar.items.ItemShape import CATEGORIES, ORIGIN_USER
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.eventcalendar.sources.SourceMatcher import NormalizedTitle
from automaton_manager.eventcalendar.sources.SourceSwitches import SOURCE_NAMES, SOURCE_OF_ORIGIN

ANY = "any"
SOURCE_USER = "user"
RULE_SOURCES = (ANY, *SOURCE_NAMES, SOURCE_USER)
MATCH_CONTAINS = "contains"
MATCH_REGEX = "regex"
MATCH_MODES = (MATCH_CONTAINS, MATCH_REGEX)
ACTION_HIDE = "hide"
ACTION_MUTE = "mute"
ACTIONS = (ACTION_HIDE, ACTION_MUTE)
RULE_FIELDS = ("id", "game", "source", "category", "match", "text", "action")


class RuleNotFound(KeyError):
    pass


class BadRule(ValueError):
    pass


@lru_cache(maxsize=256)
def _Compiled(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


def _CheckChoice(rule: dict, field: str, choices: tuple[str, ...]) -> None:
    if rule.get(field) not in choices:
        raise BadRule(f"{field} must be one of {', '.join(choices)}")


def CheckRule(rule: dict) -> None:
    """Raises BadRule with the reason a route shows. The text is checked for what its mode needs."""
    if (not isinstance(rule.get("id"), str)) or (rule["id"] == ""):
        raise BadRule("id must be a non-empty string")
    _CheckChoice(rule, "game", (ANY, *Games.GAME_KEYS))
    _CheckChoice(rule, "source", RULE_SOURCES)
    _CheckChoice(rule, "category", (ANY, *CATEGORIES))
    _CheckChoice(rule, "match", MATCH_MODES)
    _CheckChoice(rule, "action", ACTIONS)
    text = rule.get("text")
    if not isinstance(text, str):
        raise BadRule("text must be a string")
    if rule["match"] == MATCH_CONTAINS:
        if NormalizedTitle(text) == "":
            raise BadRule("text must hold at least one letter or digit")
        return
    if text == "":
        raise BadRule("the regex is empty")
    try:
        _Compiled(text)
    except re.error as error:
        raise BadRule(f"invalid regex: {error}") from error


def Rules(data: dict) -> list[dict]:
    return data.setdefault("rules", [])


def _SourceAllows(rule: dict, origin: str) -> bool:
    if rule["source"] == ANY:
        return True
    if origin == ORIGIN_USER:
        return rule["source"] == SOURCE_USER
    return SOURCE_OF_ORIGIN.get(origin) == rule["source"]


def _TitleMatches(rule: dict, name: str) -> bool:
    if rule["match"] == MATCH_CONTAINS:
        return NormalizedTitle(rule["text"]) in NormalizedTitle(name)
    return _Compiled(rule["text"]).search(name) is not None


def Matches(rule: dict, game: str, item: dict) -> bool:
    return (((rule["game"] == ANY) or (rule["game"] == game))
            and ((rule["category"] == ANY) or (rule["category"] == item.get("category")))
            and _SourceAllows(rule, item.get("origin") or ORIGIN_USER)
            and _TitleMatches(rule, item.get("name") or ""))


def ActionFor(rules: list[dict], game: str, item: dict) -> str | None:
    """ACTION_HIDE when any rule hides the item, else ACTION_MUTE when any mutes it, else None."""
    actions = {rule["action"] for rule in rules if Matches(rule, game, item)}
    if ACTION_HIDE in actions:
        return ACTION_HIDE
    if ACTION_MUTE in actions:
        return ACTION_MUTE
    return None


def AddRule(data: dict, rule: dict) -> bool:
    """False when a rule with this id already exists: a retried create is a no-op, not a duplicate."""
    CheckRule(rule)
    rules = Rules(data)
    if any(existing["id"] == rule["id"] for existing in rules):
        return False
    rules.append({field: rule[field] for field in RULE_FIELDS})
    return True


def ReplaceRule(data: dict, rule: dict) -> None:
    CheckRule(rule)
    rules = Rules(data)
    for index, existing in enumerate(rules):
        if existing["id"] == rule["id"]:
            rules[index] = {field: rule[field] for field in RULE_FIELDS}
            return
    raise RuleNotFound(rule["id"])


def DeleteRule(data: dict, ruleId: str) -> None:
    rules = Rules(data)
    kept = [rule for rule in rules if rule["id"] != ruleId]
    if len(kept) == len(rules):
        raise RuleNotFound(ruleId)
    rules[:] = kept

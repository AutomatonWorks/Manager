"""The user's "Same as..." links: an AutomatonWorks API item paired by hand with the Ennead item it duplicates, for the
twins whose titles differ too much for SourceMatcher to pair them. There is no fuzzy matching: only the user links.

A linked pair is treated exactly like a matched one: Ennead wins and the API twin is kept but never shown. Links live
in each game's entry of the calendar store ({api key: Ennead key}) and are applied when items are shown, so they
survive every refresh and an unlink shows the API item again at once. A link whose item has been pruned is dropped.
"""

from __future__ import annotations

from automaton_manager.eventcalendar.CalendarStore import GameEntry
from automaton_manager.eventcalendar.ItemEdits import GetItem, ItemNotFound, ItemRefused
from automaton_manager.eventcalendar.ItemShape import ORIGIN_AUTOMATONWORKS, ORIGIN_ENNEAD, GameOfKey


def _Pair(data: dict, key: str, otherKey: str) -> tuple[dict, dict]:
    """(Ennead item, API item) or ItemRefused with the reason."""
    first, second = GetItem(data, key), GetItem(data, otherKey)
    if GameOfKey(key) != GameOfKey(otherKey):
        raise ItemRefused("only items of the same game can be linked")
    byOrigin = {first.get("origin"): first, second.get("origin"): second}
    if set(byOrigin) != {ORIGIN_ENNEAD, ORIGIN_AUTOMATONWORKS}:
        raise ItemRefused("a link pairs one Ennead item with one AutomatonWorks API item")
    return byOrigin[ORIGIN_ENNEAD], byOrigin[ORIGIN_AUTOMATONWORKS]


def Link(data: dict, key: str, otherKey: str) -> bool:
    """False when the two are already linked to each other."""
    enneadItem, apiItem = _Pair(data, key, otherKey)
    links = GameEntry(data, GameOfKey(key))["links"]
    if links.get(apiItem["key"]) == enneadItem["key"]:
        return False
    if apiItem["key"] in links:
        raise ItemRefused(f"{apiItem['name']!r} is already linked to another item; unlink it first")
    if enneadItem["key"] in links.values():
        raise ItemRefused(f"{enneadItem['name']!r} is already linked to another item; unlink it first")
    links[apiItem["key"]] = enneadItem["key"]
    return True


def Unlink(data: dict, key: str) -> None:
    links = GameEntry(data, GameOfKey(key))["links"]
    paired = [apiKey for apiKey, enneadKey in links.items() if key in (apiKey, enneadKey)]
    if not paired:
        raise ItemNotFound(key)
    for apiKey in paired:
        del links[apiKey]


def Links(entry: dict) -> dict[str, str]:
    """The links whose two items are still stored."""
    items = entry.get("items") or {}
    return {apiKey: enneadKey for apiKey, enneadKey in (entry.get("links") or {}).items()
            if (apiKey in items) and (enneadKey in items)}


def DropDangling(data: dict) -> bool:
    changed = False
    for entry in data["games"].values():
        live = Links(entry)
        if len(live) != len(entry.get("links") or {}):
            entry["links"] = live
            changed = True
    return changed


def TwinsByEnneadKey(entry: dict) -> dict[str, dict]:
    """{Ennead key: {key, name, origin, linked}} of the API twin each Ennead item stands in for."""
    items = entry.get("items") or {}
    twins: dict[str, dict] = {}
    for item in items.values():
        if item.get("superseded_by") in items:
            twins[item["superseded_by"]] = _Twin(item, False)
    for apiKey, enneadKey in Links(entry).items():
        twins[enneadKey] = _Twin(items[apiKey], True)
    return twins


def _Twin(item: dict, linked: bool) -> dict:
    return {"key": item["key"], "name": item.get("name", ""), "origin": item.get("origin"), "linked": linked}


def WithoutLinked(report: dict | None, entry: dict) -> dict | None:
    """The discrepancy report minus the items the user linked: they are no longer "only" in one source."""
    links = Links(entry)
    if (report is None) or (not links):
        return report
    linkedKeys = set(links) | set(links.values())
    onlyApi = [brief for brief in report["only_api"] if brief["key"] not in linkedKeys]
    return {**report,
            "matched": report["matched"] + (len(report["only_api"]) - len(onlyApi)),
            "only_ennead": [brief for brief in report["only_ennead"] if brief["key"] not in linkedKeys],
            "only_api": onlyApi}

"""Pairs Ennead's items with the AutomatonWorks API's and reports where the two disagree.

Two items are the same when they are for the same game, have the same category, the same normalized title and
overlapping windows (Ennead's ids are numbers, the API's are slugs, so ids never match).

Which source wins for a matched pair: Ennead. It is the principal source for events, challenges and banners, and
its items carry Ultra's keys, which keeps imported done/snooze/reminder state attached. The API's twin is kept in
the store but marked superseded_by and never shown while Ennead is on for its game. What only the API publishes
(bounties with their multiplier, store, battle pass, patch, pre-download, maintenance, new stages, burnout) has no
Ennead twin and is shown as is. Twins whose titles differ too much are paired by hand instead (ManualLinks).

The report exists to validate the scraper: matched pairs whose start or end differ by more than DATE_TOLERANCE,
and items only one source lists (API events against Ennead events still running or to come).
"""

from __future__ import annotations

import re

# Ennead often ends at hh:59:00 where the patch notes say hh:59 or the next hour
DATE_TOLERANCE_SECONDS = 300
COMPARED_API_KIND = ":aw:events:"
COMPARED_ENNEAD_CATEGORIES = ("event",)


def NormalizedTitle(name: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name.casefold()).split())


def _Overlaps(first: dict, second: dict) -> bool:
    return (first["start_time"] < second["end_time"]) and (second["start_time"] < first["end_time"])


def _SameItem(enneadItem: dict, apiItem: dict) -> bool:
    return ((enneadItem["category"] == apiItem["category"])
            and (NormalizedTitle(enneadItem["name"]) == NormalizedTitle(apiItem["name"]))
            and _Overlaps(enneadItem, apiItem))


def MatchItems(enneadItems: list[dict], apiItems: list[dict]) -> list[tuple[dict, dict]]:
    """(Ennead item, API item) pairs, each item in at most one pair."""
    pairs = []
    taken: set[str] = set()
    for apiItem in apiItems:
        for enneadItem in enneadItems:
            if (enneadItem["key"] not in taken) and _SameItem(enneadItem, apiItem):
                taken.add(enneadItem["key"])
                pairs.append((enneadItem, apiItem))
                break
    return pairs


def _Brief(item: dict) -> dict:
    return {"key": item["key"], "name": item["name"], "start_time": item["start_time"], "end_time": item["end_time"]}


def _DatesDiffer(first: dict, second: dict) -> bool:
    return ((abs(first["start_time"] - second["start_time"]) > DATE_TOLERANCE_SECONDS)
            or (abs(first["end_time"] - second["end_time"]) > DATE_TOLERANCE_SECONDS))


def DiscrepancyReport(enneadItems: list[dict], apiItems: list[dict], now: float) -> dict:
    pairs = MatchItems(enneadItems, apiItems)
    matchedEnnead = {enneadItem["key"] for enneadItem, _ in pairs}
    matchedApi = {apiItem["key"] for _, apiItem in pairs}
    return {
        "checked_at": int(now),
        "matched": len(pairs),
        "different_dates": [{"ennead": _Brief(enneadItem), "api": _Brief(apiItem)}
                            for enneadItem, apiItem in pairs if _DatesDiffer(enneadItem, apiItem)],
        "only_ennead": [_Brief(item) for item in enneadItems
                        if (item["key"] not in matchedEnnead) and (item["category"] in COMPARED_ENNEAD_CATEGORIES)
                        and (item["end_time"] >= now)],
        "only_api": [_Brief(item) for item in apiItems
                     if (item["key"] not in matchedApi) and (COMPARED_API_KIND in item["key"])],
    }

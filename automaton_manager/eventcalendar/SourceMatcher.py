"""Pairs Ennead's items with the AutomatonWorks API's.

Two items are the same when they are for the same game, have the same category, the same normalized title (or, for
a challenge, the API's title ends with Ennead's) and overlapping windows (Ennead's ids are numbers, the API's are
slugs, so ids never match).

Which source wins for a matched pair: Ennead. It is the principal source for events, challenges and banners, and
its items carry Ultra's keys, which keeps imported done/snooze/reminder state attached. The API's twin is kept in
the store but marked superseded_by and never shown while Ennead is on for its game. What only the API publishes
(bounties with their multiplier, patch, pre-download, maintenance, a new Notorious Hunt boss) has no
Ennead twin and is shown as is. Twins whose titles differ too much are paired by hand instead (ManualLinks).
"""

from __future__ import annotations

import re


def NormalizedTitle(name: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name.casefold()).split())


def _Overlaps(first: dict, second: dict) -> bool:
    return (first["start_time"] < second["end_time"]) and (second["start_time"] < first["end_time"])


def _SameTitle(enneadItem: dict, apiItem: dict) -> bool:
    enneadTitle = NormalizedTitle(enneadItem["name"])
    apiTitle = NormalizedTitle(apiItem["name"])
    if apiTitle == enneadTitle:
        return True
    # Ennead names a challenge alone ("Fiction Made Truth"), the patch notes after its mode ("Pure Fiction: ...")
    return (apiItem["category"] == "challenge") and apiTitle.endswith(f" {enneadTitle}")


def _SameItem(enneadItem: dict, apiItem: dict) -> bool:
    return ((enneadItem["category"] == apiItem["category"])
            and _SameTitle(enneadItem, apiItem)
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

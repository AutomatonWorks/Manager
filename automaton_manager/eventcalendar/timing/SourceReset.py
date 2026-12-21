"""Settings > Sources > Clear: one game's calendar from scratch. Every item Ennead or the AutomatonWorks API brought is
deleted, edited or not, with the done, snooze and reminder state on it; the game's "Mark as duplicate" links go with
them and both fetch stamps are reset, so the next refresh fetches the two sources again. The user's own items, the
filter rules and the other games are untouched."""

from __future__ import annotations

from automaton_manager.eventcalendar.CalendarStore import GameEntry
from automaton_manager.eventcalendar.items.ItemShape import SOURCE_ORIGINS


def ClearSources(store: dict, game: str) -> int:
    """How many items were deleted."""
    entry = GameEntry(store, game)
    items = entry["items"]
    sourceKeys = [key for key, item in items.items() if item.get("origin") in SOURCE_ORIGINS]
    for key in sourceKeys:
        del items[key]
    entry["links"] = {}
    entry["fetched"] = 0
    entry["aw_fetched"] = 0
    entry["aw_document"] = None
    return len(sourceKeys)

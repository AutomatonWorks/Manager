"""Folding a fresh batch from one source into the store, and moving stored times when a game's region changes.

Trust rules for a re-poll:
  - user_edited is final: nothing a source says changes the item, only its upstream snapshot.
  - Neither source is trusted for an item already live: Ennead has dropped items before their real end, so once
    one runs the store is the truth for it until it ends.
  - A source that stops mentioning an item never deletes it; only age (PruneExpired) or the user does.
  - Every account's done is cleared when a new window ends later than the old one (a periodic item reusing its key); a
    correction that keeps or shortens the window keeps it.
  - Undated items (start and end both missing) are skipped, and so is anything already old enough to prune.
"""

from __future__ import annotations

from automaton_manager.eventcalendar import Games
from automaton_manager.eventcalendar.CalendarStore import GameEntry
from automaton_manager.eventcalendar.ItemShape import (
    DONE_FIELDS,
    ITEM_DEFAULTS,
    ORIGIN_AUTOMATONWORKS,
    ORIGIN_ENNEAD,
    SEED_FIELDS,
    STATE_DEFAULTS,
    UPSTREAM_FIELDS,
    IsPrunable,
    NewItem,
)

HOUR = 3600
CONTENT_FIELDS = ("name", "start_time", "end_time", "multiplier")


def Upstream(fresh: dict) -> dict:
    return {field: fresh.get(field, ITEM_DEFAULTS[field]) for field in UPSTREAM_FIELDS}


def _Created(game: str, fresh: dict, origin: str) -> dict:
    item = NewItem(key=fresh["key"], game=game, origin=origin)
    for field in SEED_FIELDS:
        if fresh.get(field) is not None:
            item[field] = fresh[field]
    item["upstream"] = Upstream(fresh)
    item["server_fields"] = list(fresh.get("server_fields") or [])
    return item


def _TakeNewContent(current: dict, fresh: dict) -> bool:
    freshContent = {field: fresh.get(field, current.get(field, ITEM_DEFAULTS[field])) for field in CONTENT_FIELDS}
    if all(current.get(field, ITEM_DEFAULTS[field]) == value for field, value in freshContent.items()):
        return False
    oldEnd = current.get("end_time")
    newEnd = freshContent["end_time"]
    if oldEnd and newEnd and (newEnd > oldEnd):
        for state in (current.get("accounts") or {}).values():
            for field in DONE_FIELDS:
                state[field] = STATE_DEFAULTS[field]
    current.update(freshContent)
    current["server_fields"] = list(fresh.get("server_fields") or [])
    return True


def UpsertFromSource(store: dict, game: str, items: list[dict], origin: str, now: float) -> bool:
    """Merge a fresh batch ({key, category, name, start_time, end_time, ...}) for one game. True when the store
    changed and needs saving."""
    existing = GameEntry(store, game)["items"]
    dirty = False
    for fresh in items:
        if (not fresh.get("start_time")) and (not fresh.get("end_time")):
            continue
        if IsPrunable(fresh, now, []):
            continue
        current = existing.get(fresh["key"])
        if current is None:
            existing[fresh["key"]] = _Created(game, fresh, origin)
            dirty = True
            continue
        upstream = Upstream(fresh)
        if current.get("upstream") != upstream:
            current["upstream"] = upstream
            dirty = True
        if current.get("user_edited"):
            continue
        if current.get("end_time") and (current["end_time"] >= now):
            continue
        dirty = _TakeNewContent(current, fresh) or dirty
    return dirty


def _Shift(target: dict | None, fields, delta: int) -> None:
    if not target:
        return
    for field in fields:
        if target.get(field) is not None:
            target[field] += delta


def ShiftBanners(banners: dict | None, delta: int) -> None:
    if (not banners) or (not delta):
        return
    _Shift(banners, ("end_time",), delta)
    _Shift(banners.get("special"), ("end_time",), delta)
    for span in banners.get("calendar") or []:
        _Shift(span, ("start_time", "end_time"), delta)


def ApplyRegion(store: dict, game: str, settings: dict[str, dict]) -> bool:
    """Re-express a game's stored source times for its current region: Ennead items and banners by the change of
    the CN shift, and the AutomatonWorks API fields given in server time by the change of the region offset. A
    coordinate fix rather than a content update, so it reaches live and edited items too (Ultra's A2 fix)."""
    entry = GameEntry(store, game)
    changed = False
    shiftDelta = Games.EnneadShiftSeconds(settings, game) - entry["api_shift"]
    if shiftDelta:
        for item in entry["items"].values():
            if item.get("origin") == ORIGIN_ENNEAD:
                _Shift(item, ("start_time", "end_time"), shiftDelta)
                _Shift(item.get("upstream"), ("start_time", "end_time"), shiftDelta)
        ShiftBanners(entry["banners"], shiftDelta)
        entry["api_shift"] += shiftDelta
        changed = True
    offset = Games.RegionOffsetHours(settings, game)
    if (entry["aw_offset"] is not None) and (entry["aw_offset"] != offset):
        delta = (entry["aw_offset"] - offset) * HOUR
        for item in entry["items"].values():
            if item.get("origin") == ORIGIN_AUTOMATONWORKS:
                _Shift(item, item.get("server_fields") or [], delta)
                _Shift(item.get("upstream"), item.get("server_fields") or [], delta)
        entry["aw_offset"] = offset
        changed = True
    return changed

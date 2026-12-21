"""Folding a fresh batch from one source into the store, and moving stored times when a game's region changes.

Trust rules for a re-poll:
  - user_edited is final: nothing a source says changes the item, only its upstream snapshot.
  - Neither source is trusted for an item already live: Ennead has dropped items before their real end, so once
    one runs the store is the truth for it until it ends. The exception is a time stored as server time that the
    source now pins to an exact instant (_TakePinnedTimes).
  - A source that stops mentioning an item never deletes it; only age (PruneExpired) or the user does.
  - Every account's done is cleared when a new window ends later than the old one (a periodic item reusing its key); a
    correction that keeps or shortens the window keeps it.
  - Undated items (start and end both missing) are skipped, and so is anything already old enough to prune.
"""

from __future__ import annotations

from automaton_manager.eventcalendar.CalendarStore import GameEntry
from automaton_manager.eventcalendar.items.ItemShape import (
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
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.eventcalendar.timing import EnneadTimes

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


def _TakePinnedTimes(current: dict, fresh: dict) -> bool:
    """A time stored as server time that the fresh batch pins to an exact instant (an Ennead time placed before the
    patch boundaries were known, then snapped to one) is a placement fix, so even a live item takes it."""
    freshServer = fresh.get("server_fields") or []
    storedServer = current.get("server_fields") or []
    pinned = [field for field in EnneadTimes.TIME_FIELDS
              if (field in storedServer) and (field not in freshServer) and fresh.get(field)]
    for field in pinned:
        current[field] = fresh[field]
    if pinned:
        current["server_fields"] = [field for field in storedServer if field not in pinned]
    return bool(pinned)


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
            dirty = _TakePinnedTimes(current, fresh) or dirty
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


def _MoveServerFields(entry: dict, origin: str, delta: int) -> None:
    for item in entry["items"].values():
        if item.get("origin") == origin:
            _Shift(item, item.get("server_fields") or [], delta)
            _Shift(item.get("upstream"), item.get("server_fields") or [], delta)


def _PlaceLegacyEnneadItems(entry: dict, accountOffset: int, playerOffset: int) -> None:
    """Items stored before Ennead's times were placed field by field had both times moved by one shift (api_shift),
    as if Ennead's account were always on Asia: take it back off and place them again, live and edited ones too."""
    boundaries = EnneadTimes.PatchBoundaries(entry)
    for item in entry["items"].values():
        if item.get("origin") != ORIGIN_ENNEAD:
            continue
        for times in (item, item.get("upstream")):
            if times:
                _Shift(times, EnneadTimes.TIME_FIELDS, -entry["api_shift"])
        item["server_fields"] = EnneadTimes.PlaceTimes(item, boundaries, accountOffset, playerOffset)
        if item.get("upstream"):
            EnneadTimes.PlaceTimes(item["upstream"], boundaries, accountOffset, playerOffset)


def _ApplyEnneadRegion(entry: dict, offset: int) -> bool:
    changed = False
    accountOffset = EnneadTimes.AccountOffsetHours(entry["challenges"])
    if entry["ennead_offset"] is None:
        _PlaceLegacyEnneadItems(entry, accountOffset, offset)
        entry["ennead_offset"] = offset
        changed = True
    elif entry["ennead_offset"] != offset:
        _MoveServerFields(entry, ORIGIN_ENNEAD, (entry["ennead_offset"] - offset) * HOUR)
        entry["ennead_offset"] = offset
        changed = True
    bannerDelta = EnneadTimes.ShiftSeconds(accountOffset, offset) - entry["api_shift"]
    if bannerDelta:
        ShiftBanners(entry["banners"], bannerDelta)
        entry["api_shift"] += bannerDelta
        changed = True
    return changed


def ApplyRegion(store: dict, game: str, settings: dict[str, dict]) -> bool:
    """Re-express a game's stored source times for its current region: the fields each source gave in server time
    move by the change of the region offset, Ennead's banners by the change of their single shift. A coordinate fix
    rather than a content update, so it reaches live and edited items too (Ultra's A2 fix)."""
    entry = GameEntry(store, game)
    offset = Games.RegionOffsetHours(settings, game)
    changed = _ApplyEnneadRegion(entry, offset)
    if (entry["aw_offset"] is not None) and (entry["aw_offset"] != offset):
        _MoveServerFields(entry, ORIGIN_AUTOMATONWORKS, (entry["aw_offset"] - offset) * HOUR)
        entry["aw_offset"] = offset
        changed = True
    return changed

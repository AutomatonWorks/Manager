"""The calendar's part of a backup: only what the user made or changed (Ultra's backup.collect / _apply_calendar).

Items from a source (Ennead, the AutomatonWorks API) are the source's cache. One goes into a bundle only when the user
edited it or put state on it (done, a reminder, a snooze), and a restore replaces only that user layer: a source item
missing from the bundle loses its edits and state but stays in the store, and the source cache fields of an item that
is in it (its upstream snapshot, server-time fields, superseded_by) are kept as the store has them.
"""

from __future__ import annotations

from automaton_manager.backups.BundleFormat import IsInt, IsNumber
from automaton_manager.eventcalendar import Games
from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.CalendarStore import GameEntry
from automaton_manager.eventcalendar.ItemShape import (
    CATEGORIES,
    DONE_FIELDS,
    ITEM_DEFAULTS,
    ORIGIN_USER,
    SOURCE_ORIGINS,
    NewItem,
)
from automaton_manager.icons.IconValue import CleanIcon

# state the user set by hand on an otherwise untouched source item
USER_STATE_FIELDS = (*DONE_FIELDS, "remind_at", "reminder_due_at", "snoozed_until")
# what the source keeps up to date on its own items; never part of a bundle
CACHE_FIELDS = ("upstream", "server_fields", "superseded_by")
# what makes an item itself; a reset never touches them
IDENTITY_FIELDS = ("key", "game", "origin")

_NUMBER_FIELDS = ("start_time", "end_time", "remind_at", "reminder_due_at", "snoozed_until", "done_occurrence",
                  "red_h", "amber_h", "lead_h")
_INT_FIELDS = ("repeat_days", "repeat_monthly_day", "days_per_week", "done_count", "multiplier")
_BOOL_FIELDS = ("done", "user_edited")
_TEXT_FIELDS = ("name", "icon")


def IsUserContent(item: dict) -> bool:
    if (item.get("origin") == ORIGIN_USER) or item.get("user_edited"):
        return True
    return any(item.get(field, ITEM_DEFAULTS[field]) != ITEM_DEFAULTS[field] for field in USER_STATE_FIELDS)


def Collect(calendar: CalendarService) -> dict:
    with calendar.store.Transaction() as (data, _mark):
        items = [{field: value for field, value in item.items() if field not in CACHE_FIELDS}
                 for entry in data["games"].values() for item in entry["items"].values() if IsUserContent(item)]
    return {"items": items}


def _HasValidFields(item: dict) -> bool:
    if item.get("origin", ORIGIN_USER) not in (ORIGIN_USER, *SOURCE_ORIGINS):
        return False
    if item.get("category", ITEM_DEFAULTS["category"]) not in CATEGORIES:
        return False
    checks = ((_NUMBER_FIELDS, IsNumber), (_INT_FIELDS, IsInt), (_BOOL_FIELDS, lambda value: isinstance(value, bool)),
              (_TEXT_FIELDS, lambda value: isinstance(value, str)))
    for fields, isValid in checks:
        if any((item.get(field) is not None) and not isValid(item[field]) for field in fields):
            return False
    return True


def ItemIsValid(item: object) -> bool:
    """The key must start with its game, which is how the store finds an item's game."""
    if not isinstance(item, dict):
        return False
    key, game = item.get("key"), item.get("game")
    if (game not in Games.GAME_KEYS) or (not isinstance(key, str)) or (not key.startswith(f"{game}:")):
        return False
    return _HasValidFields(item)


def _Sanitized(raw: dict) -> dict:
    item = NewItem(**{field: value for field, value in raw.items()
                      if (field in ITEM_DEFAULTS) and (field not in CACHE_FIELDS)})
    item["icon"] = CleanIcon(item["icon"])
    return item


def _ResetUserLayer(item: dict) -> None:
    """Back to what the source says: every field the user can change to its default, then the source's own copy."""
    for field, default in ITEM_DEFAULTS.items():
        if (field not in IDENTITY_FIELDS) and (field not in CACHE_FIELDS):
            item[field] = list(default) if isinstance(default, list) else default
    if item.get("upstream"):
        item.update(item["upstream"])


def _DropUserContentNotIn(data: dict, keep: set[str], dryRun: bool) -> tuple[int, int]:
    """A user item missing from the bundle is deleted, the user layer of a source item reset. (removed, reset)"""
    removed = reset = 0
    for entry in data["games"].values():
        for key, item in list(entry["items"].items()):
            if (key in keep) or not IsUserContent(item):
                continue
            if item.get("origin") == ORIGIN_USER:
                removed += 1
                if not dryRun:
                    del entry["items"][key]
            else:
                reset += 1
                if not dryRun:
                    _ResetUserLayer(item)
    return removed, reset


def _Put(data: dict, item: dict) -> None:
    items = GameEntry(data, item["game"])["items"]
    existing = items.get(item["key"])
    if existing is not None:
        for field in CACHE_FIELDS:
            item[field] = existing.get(field, ITEM_DEFAULTS[field])
    items[item["key"]] = item


def Apply(calendar: CalendarService, section: dict, dryRun: bool) -> tuple[dict, list[str]]:
    rawItems = section.get("items") or []
    items = [_Sanitized(raw) for raw in rawItems if ItemIsValid(raw)]
    warnings = []
    if len(items) < len(rawItems):
        warnings.append(f"{len(rawItems) - len(items)} calendar item(s) skipped: missing or malformed key, game or "
                        f"field types")
    with calendar.store.Transaction() as (data, mark):
        removed, reset = _DropUserContentNotIn(data, {item["key"] for item in items}, dryRun)
        if not dryRun:
            for item in items:
                _Put(data, item)
            mark()
    return {"set": len(items), "removed": removed, "reset": reset}, warnings

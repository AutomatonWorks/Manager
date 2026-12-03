"""Changes to single items: create, edit, done, delete, snooze, reminder and revert to the source's original.

Errors carry the reason the route returns: ItemNotFound is a 404, ItemRefused a 409 or 422.
"""

from __future__ import annotations

import secrets

from automaton_manager.eventcalendar.CalendarStore import GameEntry
from automaton_manager.eventcalendar.ItemShape import (
    ITEM_DEFAULTS,
    ORIGIN_USER,
    UPSTREAM_FIELDS,
    GameOfKey,
    IsSnoozed,
    NewItem,
)

DAY = 86400
USER_KEY_PREFIX = "file:manual:User"


class ItemNotFound(KeyError):
    pass


class ItemRefused(ValueError):
    pass


def GetItem(data: dict, key: str) -> dict:
    item = data["games"].get(GameOfKey(key), {}).get("items", {}).get(key)
    if item is None:
        raise ItemNotFound(key)
    return item


def CreateUserItem(data: dict, game: str, fields: dict, key: str | None = None) -> tuple[str, bool]:
    """(key, created). A client-chosen key makes a retried create a no-op instead of a duplicate."""
    if key is None:
        key = f"{game}:{USER_KEY_PREFIX}{secrets.token_hex(4)}"
    elif GameOfKey(key) != game:
        raise ItemRefused(f"key {key!r} does not start with {game}:")
    items = GameEntry(data, game)["items"]
    if key in items:
        return key, False
    items[key] = NewItem(key=key, game=game, origin=ORIGIN_USER, user_edited=True, **fields)
    return key, True


def UpdateItem(data: dict, key: str, fields: dict) -> bool:
    """Edit any item and pin it against its source; a save that changes nothing pins nothing."""
    item = GetItem(data, key)
    changed = any(item.get(name, ITEM_DEFAULTS.get(name)) != value for name, value in fields.items())
    if changed:
        item.update(fields)
        item["user_edited"] = True
    return changed


def SetDone(data: dict, key: str, done: bool, occurrence: int | None, quota: dict | None) -> None:
    item = GetItem(data, key)
    item["done"] = done
    if done and (occurrence is not None):
        item["done_occurrence"] = occurrence
    if quota:
        item.update(quota)


def DeleteItem(data: dict, key: str) -> str:
    """A user item is removed; any other is only marked done, since its source would bring it back.
    Returns "deleted" or "done"."""
    item = GetItem(data, key)
    if item.get("origin") == ORIGIN_USER:
        del data["games"][GameOfKey(key)]["items"][key]
        return "deleted"
    item["done"] = True
    return "done"


def SetSnooze(data: dict, key: str, until: int | None) -> None:
    GetItem(data, key)["snoozed_until"] = until


def SetReminder(data: dict, key: str, days: float | None, now: float) -> None:
    item = GetItem(data, key)
    item["remind_at"] = (now + (days * DAY)) if days else None
    item["reminder_due_at"] = None


def EditedFields(item: dict) -> list[str]:
    """The fields of a pinned source item that no longer match what its source says now."""
    upstream = item.get("upstream")
    if (item.get("origin") == ORIGIN_USER) or (not item.get("user_edited")) or (not upstream):
        return []
    return [name for name in UPSTREAM_FIELDS if item.get(name, ITEM_DEFAULTS[name]) != upstream.get(name)]


def RevertItem(data: dict, key: str) -> None:
    """Put a pinned source item back to what its source says and let the source update it again."""
    item = GetItem(data, key)
    if item.get("origin") == ORIGIN_USER:
        raise ItemRefused("a user item has no original to revert to")
    if not item.get("user_edited"):
        raise ItemRefused("the item has not been edited")
    if not item.get("upstream"):
        raise ItemRefused("the source's original of this item is not known yet")
    item.update(item["upstream"])
    item["user_edited"] = False


def PopDueReminders(data: dict, now: float) -> tuple[list[str], bool]:
    """Turn every reminder whose time has come into a due one, shown until the user clears it. One that comes due
    while snoozed is dropped. One re-armed because its push reached nobody (ReminderPush) keeps its first due time.
    Returns (keys now due, whether anything changed)."""
    popped = []
    changed = False
    for entry in data["games"].values():
        for key, item in entry["items"].items():
            remindAt = item.get("remind_at")
            if (not remindAt) or (remindAt > now):
                continue
            item["remind_at"] = None
            changed = True
            if not IsSnoozed(item, now):
                item["reminder_due_at"] = item.get("reminder_due_at") or remindAt
                popped.append(key)
    return popped, changed

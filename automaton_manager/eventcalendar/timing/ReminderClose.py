"""Takes back the push of a reminder the user has dealt with: done, snoozed, cleared, set again or deleted."""

from __future__ import annotations

from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.items.ItemShape import ForAccount, GameOfKey, IsSnoozed
from automaton_manager.eventcalendar.items.Rendering import ItemRows
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.webpush.ShownPushes import Close


def _AccountItem(data: dict, key: str, account: str) -> dict | None:
    item = data["games"].get(GameOfKey(key), {}).get("items", {}).get(key)
    return None if (item is None) else ForAccount(item, account)


def _IsDone(service: CalendarService, item: dict, now: float) -> bool:
    """Done for the current occurrence: a recurring item keeps the done of an earlier one."""
    rows = ItemRows(item, now, {}, Games.ServerTimezone(service.gameSettings, GameOfKey(item["key"])))
    return rows[0]["done"] if rows else bool(item["done"])


def Remember(service: CalendarService, tag: str, key: str, account: str) -> None:
    item = _AccountItem(service.store.Load(), key, account)
    # one already done when it was pushed is not closed for being done
    doneBefore = (item is not None) and _IsDone(service, item, service.Now())
    service.shownReminders.Add(tag, {"key": key, "account": account, "doneBefore": doneBefore})


def CloseOutdated(service: CalendarService, close: Close) -> None:
    data = service.store.Load()
    now = service.Now()

    def Holds(about: dict) -> bool:
        item = _AccountItem(data, about["key"], about["account"])
        if (item is None) or (item["reminder_due_at"] is None) or IsSnoozed(item, now):
            return False
        return about["doneBefore"] or (not _IsDone(service, item, now))

    service.shownReminders.CloseOutdated(Holds, close)

"""Calendar reminders that came due, pushed to the subscribed browsers as "<Game> event reminder" with the item's
name, one push per account: when the game has more than one account the title ends in " (<account name>)". A
reminder of an account that does not notify (AccountTracking.Notifies) stays due on the item and is not pushed. One that no browser took
is re-armed for the next tick until its event starts or, when it came due on an event already running, until that
occurrence ends (Ultra's requeue). Runs on the calendar poller's worker thread."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from automaton_manager.eventcalendar.accounts.CalendarAccounts import AccountTracking
from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.items.ItemShape import EditState, GameOfKey
from automaton_manager.eventcalendar.items.ItemVisibility import MayNotify
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.eventcalendar.timing import ReminderClose
from automaton_manager.eventcalendar.timing.Timing import CurrentOccurrence

log = logging.getLogger("automaton_manager.calendar")

# (title, body, tag) -> how many browsers took it; webpush.PushSender.Notify
type Notify = Callable[[str, str, str], int]


@dataclass(frozen=True)
class DueReminder:
    key: str
    game: str
    account: str
    name: str
    title: str
    # retried until then; None when the item has no dates to tell
    retryUntil: int | None


def _RetryDeadline(service: CalendarService, item: dict, game: str, now: float) -> int | None:
    if (item.get("start_time") is None) or (item.get("end_time") is None):
        return None
    start, end = CurrentOccurrence(item, now, Games.ServerTimezone(service.gameSettings, game))
    return start if (start > now) else end


def _Title(service: CalendarService, tracking: AccountTracking, game: str, account: str) -> str:
    label = service.gameSettings.get(game, {}).get("label") or Games.GAME_LABELS.get(game, game)
    name = tracking.PushName(game, account)
    return f"{label} event reminder ({name})" if name else f"{label} event reminder"


def DueReminders(service: CalendarService, due: list[tuple[str, str]], now: float) -> list[DueReminder]:
    """What the pushes need, read right after the tick that popped these (key, account). An item a rule hides or
    mutes, or one whose source is switched off, is left out: it stays due on its row, it is just never pushed."""
    tracking = service.Tracking()
    data = service.store.Load()
    verdict = service.VerdictIn(data)
    reminders = []
    for key, account in due:
        game = GameOfKey(key)
        item = data["games"].get(game, {}).get("items", {}).get(key)
        if (item is None) or (not tracking.Notifies(game, account)) or not MayNotify(verdict(game, item)):
            continue
        reminders.append(DueReminder(key, game, account, item.get("name", ""),
                                     _Title(service, tracking, game, account),
                                     _RetryDeadline(service, item, game, now)))
    return reminders


def Requeue(service: CalendarService, reminder: DueReminder) -> bool:
    """Re-arms the reminder for the next tick. False once its retry window has closed, the item is gone, or the user
    meanwhile set a new reminder on it or cleared the due one."""
    now = service.Now()
    if (reminder.retryUntil is None) or (now >= reminder.retryUntil):
        return False
    with service.store.Transaction() as (data, mark):
        item = data["games"].get(reminder.game, {}).get("items", {}).get(reminder.key)
        if item is None:
            return False
        state = EditState(item, reminder.account)
        if state["remind_at"] or (state["reminder_due_at"] is None):
            return False
        state["remind_at"] = now
        mark()
    return True


def PushReminders(service: CalendarService, reminders: list[DueReminder], notify: Notify) -> None:
    for reminder in reminders:
        if not service.Tracking().Notifies(reminder.game, reminder.account):
            continue
        tag = f"event:{reminder.account}:{reminder.key}"
        try:
            sent = notify(reminder.title, reminder.name or "event", tag)
        except Exception as error:
            log.warning("event reminder push failed: %s", error)
            sent = 0
        if sent:
            ReminderClose.Remember(service, tag, reminder.key, reminder.account)
            log.info("event reminder pushed to %d browser(s): %s", sent, reminder.name)
        elif Requeue(service, reminder):
            log.info("event reminder not delivered, retrying next tick: %s", reminder.name)
        else:
            log.warning("event reminder not delivered and past its retry window: %s", reminder.name)


def TickAndPush(service: CalendarService, notify: Notify) -> list[tuple[str, str]]:
    """One poller cycle: the calendar's tick, then a push for every reminder it turned due. Returns their
    (key, account)."""
    now = service.Now()
    due = service.Tick(now)
    PushReminders(service, DueReminders(service, due, now), notify)
    return due

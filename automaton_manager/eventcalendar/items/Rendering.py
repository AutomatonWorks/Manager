"""What the calendar shows: each stored item's current occurrence, plus a read-only preview of the next one for a
done recurring or repeatable item, with its traffic-light level and countdown data.

Rows keep the stored fields and add: file_key (the stored key; a preview's key ends in ":next"), the occurrence's
start_time/end_time with the stored window in base_start/base_end, level, soon, preview, pending, snoozed,
snooze_max (the latest a snooze may run to), recurring, reminder_due, edited_fields and revertable; and from the
filters: hidden (a HIDE rule catches it), muted (a MUTE rule does) and twin (the other source's item it stands in
for, see ManualLinks).

An item gets its rows once per tracked account it is for (ItemShape.AccountsOf), each with that account's done,
snooze and reminder state and the account's id in "account". Rows of different accounts share the item's key.
"""

from __future__ import annotations

from datetime import UTC, timezone

from automaton_manager.eventcalendar.items import Levels, ManualLinks
from automaton_manager.eventcalendar.items.ItemEdits import EditedFields
from automaton_manager.eventcalendar.items.ItemShape import (
    CATEGORY_ORDER,
    DAY,
    ORIGIN_USER,
    PAST_RETENTION_DAYS,
    AccountsOf,
    ForAccount,
    IsSnoozed,
)
from automaton_manager.eventcalendar.items.ItemVisibility import VERDICT_OFF, ShowAll, Verdict
from automaton_manager.eventcalendar.timing.CalendarRules import ACTION_HIDE, ACTION_MUTE
from automaton_manager.eventcalendar.timing.Timing import (
    REPEAT_PREVIEW_SECONDS,
    CurrentOccurrence,
    DailyResetBounds,
    IsDoneNow,
    IsRecurring,
    WeekIsUsedUp,
    WeeklyResetBounds,
)

NEXT_SUFFIX = ":next"
LAST_SORT_KEY = 1 << 62


def _Row(item: dict, occStart: int, occEnd: int, done: bool, now: float, thresholds: dict,
         preview: bool = False, snoozeMax: int | None = None) -> dict:
    level, soon = Levels.LevelFor(occStart, occEnd, now, item, done, thresholds)
    snoozed = IsSnoozed(item, now)
    editedFields = EditedFields(item)
    row = {**item,
           "key": item["key"] + (NEXT_SUFFIX if preview else ""), "file_key": item["key"],
           "start_time": occStart, "end_time": occEnd,
           "base_start": item["start_time"], "base_end": item["end_time"],
           "done": done, "level": level, "soon": soon and (not snoozed), "preview": preview,
           "pending": occStart > now, "snoozed": snoozed, "snooze_max": snoozeMax or occEnd,
           "recurring": IsRecurring(item) or bool(item.get("days_per_week")),
           "reminder_due": item.get("reminder_due_at") is not None,
           "edited_fields": editedFields,
           "revertable": bool(item.get("user_edited")) and (item.get("origin") != ORIGIN_USER)
                         and bool(item.get("upstream"))}
    if preview:
        row["soon"] = (not snoozed) and ((occStart - now) <= REPEAT_PREVIEW_SECONDS)
    return row


def _RepeatableRows(item: dict, now: float, thresholds: dict, tz: timezone) -> list[dict]:
    """A repeatable item shows today's game day; once done (or out of days this week) it shows as done, with a
    preview of when it is back."""
    currentReset, nextReset = DailyResetBounds(now, tz)
    weekStart, weekEnd = WeeklyResetBounds(now, tz)
    weekUsed = WeekIsUsedUp(item, weekStart)
    doneToday = bool(item.get("done")) and (item.get("done_occurrence") == currentReset)
    if not (weekUsed or doneToday):
        return [_Row(item, currentReset, nextReset, False, now, thresholds, snoozeMax=item["end_time"])]
    rows = [_Row(item, currentReset, nextReset, True, now, thresholds)]
    backAt = weekEnd if weekUsed else nextReset
    if backAt < item["end_time"]:
        rows.append(_Row(item, backAt, backAt + (nextReset - currentReset), False, now, thresholds, preview=True))
    return rows


def _OccurrenceRows(item: dict, now: float, thresholds: dict, tz: timezone) -> list[dict]:
    occStart, occEnd = CurrentOccurrence(item, now, tz)
    done = IsDoneNow(item, occStart)
    if done and (occEnd < now):
        return []
    if (not done) and (occEnd < (now - (PAST_RETENTION_DAYS * DAY))):
        return []
    rows = [_Row(item, occStart, occEnd, done, now, thresholds)]
    if done and IsRecurring(item):
        nextStart, nextEnd = CurrentOccurrence(item, occEnd, tz)
        if nextStart > occStart:
            rows.append(_Row(item, nextStart, nextEnd, False, now, thresholds, preview=True))
    return rows


def ItemRows(item: dict, now: float, thresholds: dict, tz: timezone) -> list[dict]:
    if (item.get("start_time") is None) or (item.get("end_time") is None):
        return []
    if item.get("days_per_week") and (item["start_time"] <= now <= item["end_time"]):
        return _RepeatableRows(item, now, thresholds, tz)
    return _OccurrenceRows(item, now, thresholds, tz)


def _StandsIn(items: dict, winnerKey: str | None, game: str, verdict: Verdict) -> bool:
    """Whether a twin is left out because its winner stands in for it; not when the winner's source is switched
    off, which would leave the event shown by neither."""
    if not winnerKey:
        return False
    winner = items.get(winnerKey)
    return (winner is None) or (verdict(game, winner) != VERDICT_OFF)


def _AccountRows(item: dict, tracked: list[str], now: float, thresholds: dict, tz: timezone) -> list[dict]:
    rows = []
    for account in AccountsOf(item, tracked):
        for row in ItemRows(ForAccount(item, account), now, thresholds, tz):
            row["account"] = account
            rows.append(row)
    return rows


def _GameRows(entry: dict, game: str, tracked: list[str], now: float, thresholds: dict, tz: timezone,
              verdict: Verdict) -> list[dict]:
    """Every row of one game, minus the twins another source's item stands in for and the items of a source switched
    off. A row a HIDE rule catches is kept, marked hidden, so the web can show it on request."""
    items = entry.get("items") or {}
    linked = ManualLinks.Links(entry)
    twins = ManualLinks.TwinsByEnneadKey(entry)
    rows = []
    for item in items.values():
        if _StandsIn(items, linked.get(item["key"]) or item.get("superseded_by"), game, verdict):
            continue
        action = verdict(game, item)
        if action == VERDICT_OFF:
            continue
        for row in _AccountRows(item, tracked, now, thresholds, tz):
            row["hidden"] = action == ACTION_HIDE
            row["muted"] = action == ACTION_MUTE
            row["twin"] = twins.get(item["key"])
            rows.append(row)
    return rows


def ItemsFor(data: dict, games: list[str], now: float, thresholdsByGame: dict[str, dict],
             tzByGame: dict[str, timezone], trackedByGame: dict[str, list[str]],
             verdict: Verdict = ShowAll) -> dict[str, list[dict]]:
    """{game: rows}, sorted by category and then by end, soonest first. trackedByGame: the accounts each game
    tracks."""
    result = {}
    for game in games:
        rows = _GameRows(data["games"].get(game) or {}, game, trackedByGame.get(game, []), now,
                         thresholdsByGame.get(game, {}), tzByGame.get(game, UTC), verdict)
        rows.sort(key=lambda row: (CATEGORY_ORDER.get(row["category"], len(CATEGORY_ORDER)),
                                   row["end_time"] or LAST_SORT_KEY))
        result[game] = rows
    return result

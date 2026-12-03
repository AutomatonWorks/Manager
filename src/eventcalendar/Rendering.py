"""What the calendar shows: each stored item's current occurrence, plus a read-only preview of the next one for a
done recurring or repeatable item, with its traffic-light level and countdown data.

Rows keep the stored fields and add: file_key (the stored key; a preview's key ends in ":next"), the occurrence's
start_time/end_time with the stored window in base_start/base_end, level, soon, preview, pending, snoozed,
snooze_max (the latest a snooze may run to), recurring, reminder_due, edited_fields and revertable.
"""

from __future__ import annotations

from datetime import UTC, timezone

from automaton_manager.eventcalendar import Levels
from automaton_manager.eventcalendar.ItemEdits import EditedFields
from automaton_manager.eventcalendar.ItemShape import CATEGORY_ORDER, DAY, ORIGIN_USER, PAST_RETENTION_DAYS, IsSnoozed
from automaton_manager.eventcalendar.Timing import (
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
    if (item.get("start_time") is None) or (item.get("end_time") is None) or item.get("superseded_by"):
        return []
    if item.get("days_per_week") and (item["start_time"] <= now <= item["end_time"]):
        return _RepeatableRows(item, now, thresholds, tz)
    return _OccurrenceRows(item, now, thresholds, tz)


def ItemsFor(data: dict, games: list[str], now: float, thresholdsByGame: dict[str, dict],
             tzByGame: dict[str, timezone]) -> dict[str, list[dict]]:
    """{game: rows}, sorted by category and then by end, soonest first."""
    result = {}
    for game in games:
        items = (data["games"].get(game) or {}).get("items") or {}
        thresholds = thresholdsByGame.get(game, {})
        tz = tzByGame.get(game, UTC)
        rows = [row for item in items.values() for row in ItemRows(item, now, thresholds, tz)]
        rows.sort(key=lambda row: (CATEGORY_ORDER.get(row["category"], len(CATEGORY_ORDER)),
                                   row["end_time"] or LAST_SORT_KEY))
        result[game] = rows
    return result

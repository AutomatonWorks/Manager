"""Occurrences of recurring items and the game's daily and weekly resets, in the game server's timezone.

A recurring item repeats every repeat_days days or on one day of each month (repeat_monthly_day). A repeatable item
(days_per_week > 0) is a chore tied to the daily reset, capped at that many days per week when below 7.
"""

from __future__ import annotations

import calendar as stdcalendar
from datetime import UTC, datetime, timedelta, timezone

RESET_HOUR = 4
DAY = 86400
WEEK_DAYS = 7
MONTHS_SEARCHED = 400
# a done repeatable or recurring item comes back into view this long before its next opportunity
REPEAT_PREVIEW_SECONDS = 3600


def DailyResetBounds(now: float, tz: timezone) -> tuple[int, int]:
    """The (most recent, next) daily reset around now: the game day now falls in."""
    here = datetime.fromtimestamp(now, tz)
    today = datetime(here.year, here.month, here.day, RESET_HOUR, tzinfo=tz)
    if here < today:
        return int((today - timedelta(days=1)).timestamp()), int(today.timestamp())
    return int(today.timestamp()), int((today + timedelta(days=1)).timestamp())


def WeeklyResetBounds(now: float, tz: timezone) -> tuple[int, int]:
    """The (current, next) weekly reset around now: Monday at the reset hour."""
    dayStart, _ = DailyResetBounds(now, tz)
    day = datetime.fromtimestamp(dayStart, tz)
    monday = day - timedelta(days=day.weekday())
    return int(monday.timestamp()), int((monday + timedelta(days=WEEK_DAYS)).timestamp())


def WeekIsUsedUp(item: dict, weekStart: int) -> bool:
    """Whether a capped repeatable item used up its days for the week starting at weekStart. A count left over from
    an earlier week is ignored rather than cleared, so nothing has to reset it."""
    cap = int(item.get("days_per_week") or 0)
    if (cap <= 0) or (cap >= WEEK_DAYS):
        return False
    count = int(item.get("done_count") or 0) if (item.get("done_week") == weekStart) else 0
    return count >= cap


def IsRecurring(item: dict) -> bool:
    return bool(item.get("repeat_days")) or bool(item.get("repeat_monthly_day"))


def IsDoneNow(item: dict, occStart: int) -> bool:
    """A one-off item's done is permanent; a recurring one was done only for the occurrence in done_occurrence."""
    if not item.get("done"):
        return False
    if IsRecurring(item):
        return item.get("done_occurrence") == occStart
    return True


def CurrentOccurrence(item: dict, now: float, tz: timezone = UTC) -> tuple[int, int]:
    """(start, end) of the current or next occurrence; a one-off item just returns its own window."""
    start, end = item["start_time"], item["end_time"]
    if now < start:
        return start, end
    if (item.get("repeat_monthly_day") or 0) > 0:
        return _MonthlyOccurrence(item, now, tz)
    repeatDays = item.get("repeat_days") or 0
    if repeatDays <= 0:
        return start, end
    cycle = repeatDays * DAY
    duration = end - start
    occStart = start + (int((now - start) // cycle) * cycle)
    if now >= (occStart + duration):
        occStart += cycle
    return int(occStart), int(occStart + duration)


def _MonthlyOccurrence(item: dict, now: float, tz: timezone) -> tuple[int, int]:
    """The anchor keeps its time of day; the day is clamped to each month's length."""
    start, end = item["start_time"], item["end_time"]
    duration = end - start
    base = datetime.fromtimestamp(start, tz)
    current = datetime.fromtimestamp(now, tz)
    # one month back: an occurrence that began last month may still be running
    year, month = (current.year - 1, 12) if (current.month == 1) else (current.year, current.month - 1)
    for _ in range(MONTHS_SEARCHED):
        day = min(item["repeat_monthly_day"], stdcalendar.monthrange(year, month)[1])
        occStart = int(base.replace(year=year, month=month, day=day).timestamp())
        if ((occStart + duration) > now) and (occStart >= start):
            return occStart, occStart + duration
        year, month = (year + 1, 1) if (month == 12) else (year, month + 1)
    return start, end

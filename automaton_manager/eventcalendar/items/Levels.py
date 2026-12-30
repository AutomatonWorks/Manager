"""The traffic light every calendar item and banner is coloured with. The numbers come from alerts.Thresholds.

An item's own red_h/amber_h (hours before its deadline) win; without them the game's percentages of the item's own
window apply, since event lengths vary too much for one fixed cutoff, rounded up to whole days from a week on and to
whole hours below that (web/src/lib/calendar/editing/calendarItemThresholds.ts shows the same numbers). lead_h is a different axis: how long before its
start an item counts as "soon" and moves from Upcoming onto the card.
"""

from __future__ import annotations

import math

LEVEL_NORMAL = "normal"
LEVEL_DONE = "done"
LEVEL_WARN = "warn"
LEVEL_URGENT = "urgent"

SOON_HOURS = 24
UPCOMING_HOURS = 48
HOUR = 3600
DAY_HOURS = 24
WEEK_HOURS = 7 * DAY_HOURS
# an end is often the last second or minute of its window (03:59:59, 03:59), which still counts as the whole hour
INCLUSIVE_END_SECONDS = 60
# drops binary noise, which rounding up would turn into a whole extra hour or day
NOISE_DECIMALS = 6


def _WindowHours(duration: int) -> float:
    whole = math.ceil(duration / HOUR)
    return whole if (((whole * HOUR) - duration) <= INCLUSIVE_END_SECONDS) else (duration / HOUR)


def _HoursFromPercent(gameThresholds: dict, name: str, duration: int) -> float:
    percent = gameThresholds.get(name)
    if percent is None:
        return SOON_HOURS
    windowHours = _WindowHours(duration)
    hours = round((percent * windowHours) / 100, NOISE_DECIMALS)
    step = DAY_HOURS if (windowHours >= WEEK_HOURS) else 1
    return math.ceil(hours / step) * step


def LevelFor(occStart: int, occEnd: int, now: float, item: dict, done: bool,
             gameThresholds: dict) -> tuple[str, bool]:
    """(level, soon) for one item's current occurrence. A pending item is coloured by how close its start is."""
    if done:
        return LEVEL_DONE, False
    duration = max(1, occEnd - occStart)
    redH = item.get("red_h")
    amberH = item.get("amber_h")
    leadH = item.get("lead_h")
    if redH is None:
        redH = _HoursFromPercent(gameThresholds, "urgent_pct", duration)
    if amberH is None:
        amberH = _HoursFromPercent(gameThresholds, "warn_pct", duration)
    if leadH is None:
        leadH = gameThresholds.get("lead_h", UPCOMING_HOURS)
    soon = occStart <= (now + (leadH * HOUR))
    if now < occStart:
        return _ByTimeLeft(occStart - now, redH, amberH, LEVEL_NORMAL), soon
    left = occEnd - now
    if left <= 0:
        return LEVEL_DONE, soon
    return _ByTimeLeft(left, redH, amberH, LEVEL_DONE), True


def _ByTimeLeft(left: float, redH: float, amberH: float, otherwise: str) -> str:
    if left <= (redH * HOUR):
        return LEVEL_URGENT
    if left <= (amberH * HOUR):
        return LEVEL_WARN
    return otherwise

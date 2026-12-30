"""The traffic light, occurrences of recurring items and what a row shows: ported from Ultra's timing, snooze and
monthly-occurrence tests."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from automaton_manager.eventcalendar.items.ItemShape import STATE_DEFAULTS, NewItem
from automaton_manager.eventcalendar.items.Levels import UPCOMING_HOURS, LevelFor
from automaton_manager.eventcalendar.items.Rendering import ItemsFor
from automaton_manager.eventcalendar.timing.Timing import CurrentOccurrence, DailyResetBounds, WeeklyResetBounds

HOUR = 3600
DAY = 86400
ASIA = timezone(timedelta(hours=8))


def _Ts(year, month, day, hour=0, tz=UTC):
    return int(datetime(year, month, day, hour, tzinfo=tz).timestamp())


def _Soon(now, start, gameThresholds=None, **item):
    return LevelFor(start, start + HOUR, now, item, False, gameThresholds or {})[1]


def _Rows(now, tz=UTC, **fields):
    """fields may mix the item's own with the state of its one (anonymous) account."""
    state = {name: value for name, value in fields.items() if name in STATE_DEFAULTS}
    shared = {name: value for name, value in fields.items() if name not in STATE_DEFAULTS}
    item = NewItem(key="zzz:file:manual:User1", game="zzz", category="event", name="Invented chore",
                   accounts={"": state}, **shared)
    data = {"games": {"zzz": {"items": {item["key"]: item}}}}
    return ItemsFor(data, ["zzz"], now, {}, {"zzz": tz}, {"zzz": [""]})["zzz"]


def _Current(now, **fields):
    return next(row for row in _Rows(now, **fields) if not row["preview"])


def test_SoonFallsBackToTheUpcomingHorizon():
    assert _Soon(0, (UPCOMING_HOURS - 1) * HOUR)
    assert not _Soon(0, (UPCOMING_HOURS + 1) * HOUR)
    assert _Soon(0, UPCOMING_HOURS * HOUR)


def test_TheGameLeadAndThenTheItemLeadOverrideTheHorizon():
    assert not _Soon(0, 10 * HOUR, {"lead_h": 5})
    assert _Soon(0, 10 * HOUR, {"lead_h": 20})
    assert _Soon(0, 10 * HOUR, {"lead_h": 5}, lead_h=20)


def test_LeadChangesSoonButNotTheLevel():
    level, soon = LevelFor(HOUR, 2 * HOUR, 0, {}, False, {"lead_h": 0})
    assert (level, soon) == ("urgent", False)


def test_TheItemsOwnHoursBeatTheGamePercentages():
    start, end = 0, 100 * HOUR
    assert LevelFor(start, end, end - (10 * HOUR), {}, False, {"urgent_pct": 15, "warn_pct": 40})[0] == "urgent"
    assert LevelFor(start, end, end - (30 * HOUR), {}, False, {"urgent_pct": 15, "warn_pct": 40})[0] == "warn"
    assert LevelFor(start, end, end - (30 * HOUR), {"red_h": 31}, False, {"urgent_pct": 15})[0] == "urgent"
    assert LevelFor(start, end, end - (50 * HOUR), {}, False, {"urgent_pct": 15, "warn_pct": 40})[0] == "done"
    assert LevelFor(start, end, start, {}, True, {})[0] == "done"


# (window in seconds, hours before the end it warns, hours before the end it turns urgent) at 40% and 15%; the web app's
# calendarItemThresholds.test.ts has the same rows
INHERITED = [
    (7 * DAY, 72, 48), ((7 * DAY) - 1, 72, 48), ((7 * DAY) - 60, 72, 48), ((7 * DAY) - 61, 68, 26),
    (10 * DAY, 96, 48), (14 * DAY, 144, 72), (20 * DAY, 192, 72), ((20 * DAY) - 60, 192, 72),
    (DAY, 10, 4), (DAY - 60, 10, 4), (10 * HOUR, 4, 2), (3 * HOUR, 2, 1),
]


@pytest.mark.parametrize(("window", "warnH", "urgentH"), INHERITED)
def test_InheritedThresholdsRoundUp(window, warnH, urgentH):
    table = {"urgent_pct": 15, "warn_pct": 40}

    def Level(left):
        return LevelFor(0, window, window - left, {}, False, table)[0]

    assert Level(urgentH * HOUR) == "urgent"
    assert Level((urgentH * HOUR) + 1) == "warn"
    assert Level(warnH * HOUR) == "warn"
    assert Level((warnH * HOUR) + 1) == "done"


def test_BinaryNoiseIsNotAStartedHourAndZeroStaysZero():
    end = 100 * HOUR
    table = {"urgent_pct": 0, "warn_pct": 7}
    assert LevelFor(0, end, end - (7 * HOUR), {}, False, table)[0] == "warn"
    assert LevelFor(0, end, end - (7 * HOUR) - 1, {}, False, table)[0] == "done"
    assert LevelFor(0, end, end - 1, {}, False, table)[0] == "warn"


def test_AnItemsOwnHoursAreNeverRounded():
    end = 14 * DAY
    item = {"red_h": 10.56, "amber_h": 30.5}
    table = {"urgent_pct": 15, "warn_pct": 40}
    levels = [LevelFor(0, end, end - left, item, False, table)[0] for left in (38016, 38017, 109800, 109801)]
    assert levels == ["urgent", "warn", "warn", "done"]


def test_AMonthlyOccurrenceThatCrossedTheMonthIsStillCurrent():
    start = _Ts(2026, 1, 25, 4)
    item = {"start_time": start, "end_time": start + (10 * DAY), "repeat_monthly_day": 25}
    assert CurrentOccurrence(item, _Ts(2026, 2, 1, 12)) == (start, start + (10 * DAY))
    nextStart = _Ts(2026, 2, 25, 4)
    assert CurrentOccurrence(item, _Ts(2026, 2, 6, 12)) == (nextStart, nextStart + (10 * DAY))


def test_AMonthlyOccurrenceCrossesTheYear():
    start = _Ts(2026, 12, 25, 4)
    item = {"start_time": start, "end_time": start + (10 * DAY), "repeat_monthly_day": 25}
    assert CurrentOccurrence(item, _Ts(2027, 1, 2)) == (start, start + (10 * DAY))


def test_TheMonthlyDayIsAnchoredInTheServerZone():
    start = _Ts(2026, 12, 1, 4, ASIA)
    item = {"start_time": start, "end_time": start + DAY, "repeat_monthly_day": 1}
    expected = _Ts(2027, 1, 1, 4, ASIA)
    assert CurrentOccurrence(item, _Ts(2027, 1, 1, 12, ASIA), ASIA) == (expected, expected + DAY)


def test_ResetsAreAtFourServerTimeAndMonday():
    now = _Ts(2026, 3, 4, 2, ASIA)
    assert DailyResetBounds(now, ASIA) == (_Ts(2026, 3, 3, 4, ASIA), _Ts(2026, 3, 4, 4, ASIA))
    assert WeeklyResetBounds(now, ASIA) == (_Ts(2026, 3, 2, 4, ASIA), _Ts(2026, 3, 9, 4, ASIA))


def test_ARepeatablePreviewLastsOneDay():
    now = _Ts(2026, 3, 4, 12)
    currentReset, nextReset = DailyResetBounds(now, UTC)
    rows = _Rows(now, start_time=now - (5 * DAY), end_time=now + (14 * DAY), days_per_week=3, done=True,
                 done_occurrence=currentReset)
    [preview] = [row for row in rows if row["key"].endswith(":next")]
    assert (preview["start_time"], preview["end_time"]) == (nextReset, nextReset + (nextReset - currentReset))
    assert preview["recurring"]


def test_NoRepeatablePreviewWhenTheItemEndsFirst():
    now = _Ts(2026, 3, 4, 12)
    currentReset, _ = DailyResetBounds(now, UTC)
    rows = _Rows(now, start_time=now - (5 * DAY), end_time=now + (2 * HOUR), days_per_week=3, done=True,
                 done_occurrence=currentReset)
    assert [row for row in rows if row["preview"]] == []


def test_ASnoozedItemLeavesTheCardUntilTheSnoozeEnds():
    now = 1_000_000
    snoozed = _Current(now, start_time=now - HOUR, end_time=now + (10 * DAY), snoozed_until=now + DAY)
    assert (snoozed["snoozed"], snoozed["soon"]) == (True, False)
    expired = _Current(now, start_time=now - HOUR, end_time=now + (10 * DAY), snoozed_until=now - 1)
    assert (expired["snoozed"], expired["soon"]) == (False, True)


def test_TheSnoozeCapIsTheCurrentOccurrencesEnd():
    now = 1_000_000
    assert _Current(now, start_time=now - HOUR, end_time=now + (10 * DAY))["snooze_max"] == now + (10 * DAY)
    recurring = _Current(now, start_time=now - (8 * DAY), end_time=now - (5 * DAY), repeat_days=7)
    assert (recurring["start_time"], recurring["snooze_max"]) == (now - DAY, now + (2 * DAY))
    daily = _Current(now, start_time=now - DAY, end_time=now + (10 * DAY), days_per_week=7)
    assert daily["end_time"] <= (now + DAY)
    assert daily["snooze_max"] == now + (10 * DAY)


def test_ADoneOneOffItemDropsOutOnceItEnds():
    now = 1_000_000
    assert _Rows(now, start_time=now - DAY, end_time=now - 1, done=True) == []
    assert len(_Rows(now, start_time=now - (2 * DAY), end_time=now - DAY)) == 1
    assert _Rows(now, start_time=now - (40 * DAY), end_time=now - (31 * DAY)) == []


def test_ADoneRecurringItemComesBackForItsNextOccurrence():
    now = 1_000_000
    rows = _Rows(now, start_time=now - HOUR, end_time=now + HOUR, repeat_days=7, done=True,
                 done_occurrence=now - HOUR)
    assert [(row["done"], row["preview"]) for row in rows] == [(True, False), (False, True)]
    assert rows[1]["start_time"] == (now - HOUR) + (7 * DAY)


def test_ASupersededOrUndatedItemIsNotShown():
    now = 1_000_000
    assert _Rows(now, start_time=now, end_time=now + DAY, superseded_by="zzz:events:1:Twin") == []
    assert _Rows(now, start_time=None, end_time=None) == []

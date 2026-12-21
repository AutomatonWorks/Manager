"""The countdown texts and traffic-light rules the note lines share (the helpers of Ultra's api/hoyo/format.py).

Countdowns are absolute (roadmap phase 5, #13): HoYoLAB hands back seconds left at the moment of the fetch, the fetch
stamps that moment onto the note (FETCHED_AT_KEY), and every countdown here is those seconds less the time since,
so the clock and the colour stay right however old the cache is. "now" is passed in, so the tests can pin it.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from automaton_manager.eventcalendar.items.Levels import LEVEL_DONE, LEVEL_NORMAL, LEVEL_URGENT, LEVEL_WARN

# synthetic, stamped onto the note payload by NotesFetch: the epoch its countdowns were read at
FETCHED_AT_KEY = "_fetched_at"
CHECK = "✅"
CROSS = "❌"
RESET_HOUR = 4
HOUR = 3600
DAY = 86400


def SecondsLeft(data: dict, seconds: object, now: float) -> int:
    """A countdown HoYoLAB read at the fetch, as it stands now."""
    left = int(seconds or 0)
    fetchedAt = data.get(FETCHED_AT_KEY)
    if fetchedAt is None:
        return left
    return left - int(now - fetchedAt)


def Hm(seconds: object) -> str:
    """'full' or 'Hh Mm' (both floored)."""
    secs = int(seconds or 0)
    if secs <= 0:
        return "full"
    return f"{secs // HOUR}h {(secs % HOUR) // 60:02d}m"


def Dh(seconds: object) -> str:
    """'ready', or 'Dd Hh' / 'Hh Mm' for the longer countdowns."""
    secs = int(seconds or 0)
    if secs <= 0:
        return "ready"
    days = secs // DAY
    hours = (secs % DAY) // HOUR
    if days:
        return f"{days}d {hours}h"
    return f"{hours}h {(secs % HOUR) // 60:02d}m"


def EtaClock(seconds: int, now: float) -> str:
    """The wall-clock time (24h, the server's local time) the countdown lapses; with the weekday if not today."""
    done = datetime.fromtimestamp(now + seconds)
    if done.date() == datetime.fromtimestamp(now).date():
        return done.strftime("%H:%M")
    return done.strftime("%a %H:%M")


def HmEta(seconds: object, now: float) -> str:
    secs = int(seconds or 0)
    if secs <= 0:
        return "full"
    return f"{Hm(secs)} - {EtaClock(secs, now)}"


def DhEta(seconds: object, now: float) -> str:
    secs = int(seconds or 0)
    if secs <= 0:
        return "ready"
    return f"{Dh(secs)} - {EtaClock(secs, now)}"


def Check(done: bool) -> str:
    return CHECK if done else CROSS


def FillLevel(recoverySeconds: object, th: dict) -> str:
    """A rechargeable resource by the time left until full (0 = full, regen wasted now): red inside red_h, amber
    inside amber_h, green otherwise (normal when the line's green is off)."""
    secs = int(recoverySeconds or 0)
    if secs <= (th["red_h"] * HOUR):
        return LEVEL_URGENT
    if secs <= (th["amber_h"] * HOUR):
        return LEVEL_WARN
    return LEVEL_DONE if th.get("green", True) else LEVEL_NORMAL


def SecondsToDailyReset(utcOffset: int, now: float) -> float:
    here = datetime.fromtimestamp(now, timezone(timedelta(hours=utcOffset)))
    reset = here.replace(hour=RESET_HOUR, minute=0, second=0, microsecond=0)
    if reset <= here:
        reset += timedelta(days=1)
    return (reset - here).total_seconds()


def SecondsToWeeklyReset(utcOffset: int, now: float) -> float:
    here = datetime.fromtimestamp(now, timezone(timedelta(hours=utcOffset)))
    reset = here.replace(hour=RESET_HOUR, minute=0, second=0, microsecond=0)
    # next Monday, or today
    reset += timedelta(days=(0 - here.weekday()) % 7)
    if reset <= here:
        reset += timedelta(days=7)
    return (reset - here).total_seconds()


def DailyLevel(done: bool, utcOffset: int | None, now: float, th: dict) -> str:
    """An undone daily escalates as the 04:00 server-time reset closes in. Done is ALWAYS green; the not-yet-urgent
    case is green only with the line's green on."""
    if done:
        return LEVEL_DONE
    if utcOffset is None:
        return LEVEL_NORMAL
    return FillLevel(SecondsToDailyReset(utcOffset, now), th)


def WeeklyLevel(done: bool, utcOffset: int | None, now: float, th: dict) -> str:
    """As DailyLevel, against the Monday 04:00 server-time reset."""
    if done:
        return LEVEL_DONE
    if utcOffset is None:
        return LEVEL_NORMAL
    return FillLevel(SecondsToWeeklyReset(utcOffset, now), th)


def GameDaysLeftInWeek(utcOffset: int, now: float) -> int:
    """Game days left before the Monday 04:00 server-time reset, today included."""
    # the game day starts at 04:00, so shift before taking the weekday: at Monday 02:00 the week is two hours from
    # ending, not seven days
    here = datetime.fromtimestamp(now, timezone(timedelta(hours=utcOffset))) - timedelta(hours=RESET_HOUR)
    return 7 - here.weekday()

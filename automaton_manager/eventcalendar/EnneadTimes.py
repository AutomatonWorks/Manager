"""Where Ennead's times land on the player's server.

Ennead hands over real instants, read from one HoYoLAB account per game, and that account is not on the same server
in every game (Asia for some, Europe for others). Its server is worked out from the challenge resets, which always
start at 04:00 server time.

A time next to a patch start or end is the update itself, the same instant on every server: within SNAP_SECONDS it
becomes the patch boundary (what the AutomatonWorks API says), within WORLDWIDE_SECONDS it is kept as it is. Every
other time is server time: it keeps its wall-clock time and moves to the player's server, and is listed in the item's
server_fields so a region change moves it again (Merge.ApplyRegion).
"""

from __future__ import annotations

from collections import Counter

HOUR = 3600
DAY = 86400
RESET_SECONDS = 4 * HOUR
# what api.ennead.cc used for every game before it was measured, and the answer while there are no challenges
DEFAULT_ACCOUNT_OFFSET = 8
# every UTC offset in use, in whole hours
REAL_OFFSETS = range(-12, 15)
SNAP_SECONDS = HOUR
WORLDWIDE_SECONDS = 3 * HOUR
TIME_FIELDS = ("start_time", "end_time")
PATCH_KEY_PART = ":aw:patch:"


def _ResetOffset(startTime: int) -> int | None:
    """The UTC offset that puts this start at 04:00, or None when no whole-hour one does."""
    seconds = (RESET_SECONDS - (startTime % DAY)) % DAY
    if seconds % HOUR:
        return None
    offset = seconds // HOUR
    return (offset - 24) if (offset > max(REAL_OFFSETS)) else offset


def AccountOffsetHours(challenges: list[dict]) -> int:
    """The server Ennead's account plays on, from the most common reset among the challenges' starts."""
    offsets = Counter(_ResetOffset(challenge["start_time"]) for challenge in challenges
                      if challenge.get("start_time"))
    offsets.pop(None, None)
    return offsets.most_common(1)[0][0] if offsets else DEFAULT_ACCOUNT_OFFSET


def PatchBoundaries(entry: dict) -> list[int]:
    """The starts and ends of every patch the stored AutomatonWorks API notices know."""
    boundaries = []
    for key, item in entry["items"].items():
        if PATCH_KEY_PART in key:
            boundaries += [item[field] for field in TIME_FIELDS if item.get(field)]
    return boundaries


def _Nearest(value: int, boundaries: list[int]) -> int | None:
    return min(boundaries, key=lambda boundary: abs(value - boundary)) if boundaries else None


def ShiftSeconds(accountOffset: int, playerOffset: int) -> int:
    """What moves a server time on Ennead's account's server to the same wall-clock time on the player's."""
    return (accountOffset - playerOffset) * HOUR


def PlaceTimes(times: dict, boundaries: list[int], accountOffset: int, playerOffset: int) -> list[str]:
    """Moves the Ennead times in `times` (an item or its upstream snapshot) onto the player's server, in place, and
    returns the fields left in server time."""
    serverFields = []
    for field in TIME_FIELDS:
        value = times.get(field)
        if not value:
            continue
        nearest = _Nearest(value, boundaries)
        distance = abs(value - nearest) if (nearest is not None) else None
        if (distance is not None) and (distance <= SNAP_SECONDS):
            times[field] = nearest
        elif (distance is None) or (distance > WORLDWIDE_SECONDS):
            times[field] = value + ShiftSeconds(accountOffset, playerOffset)
            serverFields.append(field)
    return serverFields

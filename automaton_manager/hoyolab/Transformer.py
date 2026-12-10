"""Parametric Transformer deadline anchoring (Ultra's api/hoyo/transformer.py).

HoYoLAB reports this one cooldown at coarse granularity (whole days while it is far out, whole hours near the end,
the finer fields pinned at zero), so any wall-clock ETA derived from it is invented. Two anchors fix that:

- the ready to cooldown transition (the moment it is used), good to one poll interval plus HoYoLAB's own ~4 min lag
  registering the use, and dependent on COOLDOWN_SECONDS being right;
- any downward tick of the reported value. HoYoLAB floors, so at the instant the report drops the true remaining is
  exactly the PREVIOUS reported value: a direct measurement that re-lands every day.

The anchors live under ANCHORS_KEY in the notes cache; NotesFetch owns the file, these functions only change the dict.
"""

from __future__ import annotations

import logging
import time

log = logging.getLogger("automaton_manager.notes")

# top-level key in the notes cache
ANCHORS_KEY = "transformer_anchors"
# synthetic, stamped onto the note payload
DEADLINE_KEY = "_transformer_deadline"
# measured 6d22h, less HoYoLAB's ~3 min use lag
COOLDOWN_SECONDS = (6 * 86400) + (22 * 3600) - 180
# poll jitter and clock skew allowed on the consistency check
_SLACK = 600
# a tick seen after a longer blackout says nothing about WHEN it ticked
_TICK_MAX_GAP = 600


def ApiSeconds(recovery: dict) -> int:
    return ((int(recovery.get("Day", 0)) * 86400) + (int(recovery.get("Hour", 0)) * 3600)
            + (int(recovery.get("Minute", 0)) * 60) + int(recovery.get("Second", 0)))


def ApiQuantum(recovery: dict) -> int:
    """How coarse the reported value is: the finest unit HoYoLAB filled in. All zero tells nothing, so the widest."""
    if int(recovery.get("Second", 0)):
        return 1
    if int(recovery.get("Minute", 0)):
        return 60
    if int(recovery.get("Hour", 0)):
        return 3600
    return 86400


def _Consistent(remaining: float, recovery: dict) -> bool:
    """Whether an anchored countdown still agrees with HoYoLAB's floored reading: the true value sits in
    [reported, reported + quantum), so an anchor BELOW the reported value is impossible, not just unlikely."""
    seconds = ApiSeconds(recovery)
    return (seconds - _SLACK) <= remaining < (seconds + ApiQuantum(recovery) + _SLACK)


def _IsTick(previousApi: int | None, currentApi: int, recovery: dict, gap: float) -> bool:
    return ((previousApi is not None) and (currentApi < previousApi)
            and ((previousApi - currentApi) <= ApiQuantum(recovery)) and (gap <= _TICK_MAX_GAP))


def Observe(anchors: dict, uid: str, transformer: dict, now: float | None = None) -> float | None:
    """Tracks this UID's cooldown, updating anchors in place; returns the anchored deadline epoch, or None when there
    is no trustworthy anchor."""
    if not (transformer or {}).get("obtained"):
        return None
    now = time.time() if (now is None) else now
    recovery = transformer.get("recovery_time") or {}
    entry = anchors.get(uid) or {}

    if recovery.get("reached"):
        anchor = entry.get("anchor")
        if anchor is not None:
            log.info("transformer ready for %s: observed cooldown %.2fh vs assumed %.2fh",
                     uid, (now - anchor) / 3600, COOLDOWN_SECONDS / 3600)
        anchors[uid] = {"reached": True}
        return None

    anchor, deadline = entry.get("anchor"), entry.get("deadline")
    previousApi, currentApi = entry.get("last_api"), ApiSeconds(recovery)
    gap = now - (entry.get("last_seen") or 0)

    if entry.get("reached"):
        anchor, deadline = now, now + COOLDOWN_SECONDS
        log.info("transformer anchored for %s: used just now, deadline in %.2fh", uid, COOLDOWN_SECONDS / 3600)
    elif _IsTick(previousApi, currentApi, recovery, gap):
        was = deadline
        deadline = now + previousApi
        log.info("transformer re-anchored for %s on a %.0fh -> %.0fh tick: deadline %+.0fs",
                 uid, previousApi / 3600, currentApi / 3600, 0 if (was is None) else (deadline - was))
    elif (deadline is not None) and (not _Consistent(deadline - now, recovery)):
        log.info("transformer anchor for %s discarded: %.2fh left by anchor, HoYoLAB says %.2fh",
                 uid, (deadline - now) / 3600, currentApi / 3600)
        anchor, deadline = None, None

    anchors[uid] = {"reached": False, "anchor": anchor, "deadline": deadline, "last_api": currentApi,
                    "last_seen": now}
    return deadline


def Annotate(anchors: dict, uid: str, data: dict) -> None:
    """Stamps the anchored deadline onto a fresh note payload, so every renderer downstream (the notes payload, the
    on-disk stale cache) counts down from the same absolute instant."""
    deadline = Observe(anchors, uid, data.get("transformer") or {})
    if deadline is not None:
        data[DEADLINE_KEY] = deadline

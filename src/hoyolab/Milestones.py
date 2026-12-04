"""Milestones (Ultra's api/hoyo/milestones.py): the moments a note line reaches its end state (a resource is full, a
countdown hit zero, the last day a weekly can still be finished). Unlike the traffic-light levels they ignore the
user's thresholds and always notify.

Each milestone is keyed by the label of the note line it belongs to, so a line hidden on the dashboard silences its
milestone too."""

from __future__ import annotations

import time

from automaton_manager.hoyolab.GameServers import ServerUtcOffset
from automaton_manager.hoyolab.NoteClock import GameDaysLeftInWeek
from automaton_manager.hoyolab.NoteLines import HSR_RESERVE_CAP
from automaton_manager.hoyolab.Transformer import DEADLINE_KEY


def ActiveMilestones(game: str, data: dict, uid: str | None = None, now: float | None = None) -> dict[str, str]:
    """{line label: message} for every milestone the note currently sits at."""
    now = time.time() if (now is None) else now
    if game == "genshin":
        return _Genshin(data, ServerUtcOffset(game, uid), now)
    if game == "hsr":
        return _Hsr(data)
    if game == "zzz":
        return _Zzz(data)
    return {}


def _ConstellationMilestone(data: dict, utcOffset: int | None, now: float) -> dict[str, str]:
    weekly = data.get("week_active_progress") or {}
    if (not weekly.get("unlock")) or (utcOffset is None):
        return {}
    current, total = weekly.get("progress_current", 0), weekly.get("progress_total", 0)
    remaining = total - current
    if (remaining > 0) and (remaining == GameDaysLeftInWeek(utcOffset, now)):
        return {"Free Constellation Event":
                f"Free Constellation Event: do it today or you won't finish the week ({current}/{total})"}
    return {}


def _Genshin(data: dict, utcOffset: int | None, now: float) -> dict[str, str]:
    out = {}
    if int(data.get("resin_recovery_time") or 0) <= 0:
        out["Resin"] = f"Resin is full ({data['current_resin']}/{data['max_resin']})"
    if int(data.get("home_coin_recovery_time") or 0) <= 0:
        out["Realm coins"] = f"Realm coins are full ({data['current_home_coin']}/{data['max_home_coin']})"
    expeditions = data.get("expeditions", [])
    if expeditions and all(entry.get("status") != "Ongoing" for entry in expeditions):
        out["Expeditions"] = "Expeditions are ready to collect"
    if _TransformerReady(data, now):
        out["Parametric Transformer"] = "Parametric Transformer is ready"
    out.update(_ConstellationMilestone(data, utcOffset, now))
    return out


def _TransformerReady(data: dict, now: float) -> bool:
    """Ready per HoYoLAB, or per our own anchored deadline, whichever says so first."""
    transformer = data.get("transformer") or {}
    if not transformer.get("obtained"):
        return False
    if (transformer.get("recovery_time") or {}).get("reached"):
        return True
    deadline = data.get(DEADLINE_KEY)
    return (deadline is not None) and (deadline <= now)


def _Hsr(data: dict) -> dict[str, str]:
    out = {}
    if int(data.get("stamina_recover_time") or 0) <= 0:
        out["Power"] = f"Trailblaze Power is full ({data['current_stamina']}/{data['max_stamina']})"
    if data.get("current_reserve_stamina", 0) >= HSR_RESERVE_CAP:
        out["Reserve"] = f"Reserved Trailblaze Power is full ({HSR_RESERVE_CAP}/{HSR_RESERVE_CAP})"
    return out


def _Zzz(data: dict) -> dict[str, str]:
    energy = data.get("energy", {})
    if int(energy.get("restore") or 0) > 0:
        return {}
    progress = energy.get("progress", {})
    return {"Battery": f"Battery is full ({progress.get('current', 0)}/{progress.get('max', 0)})"}

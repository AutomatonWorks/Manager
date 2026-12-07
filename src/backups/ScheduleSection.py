"""The schedules' part of a backup (Ultra's _apply_schedules): every stored schedule, as schedules.json holds it.

A bundle is untrusted: each schedule is reshaped to the fields the scheduler reads, its time normalized and its days
kept to the week. One the schedule routes would refuse (no valid time, or a macro) is skipped with a warning; one for
a client this manager does not know is kept, with a warning.
"""

from __future__ import annotations

from automaton_manager.backups.BundleFormat import IsInt
from automaton_manager.schedules import ScheduleStore
from automaton_manager.server.ServerContext import ServerContext


def Collect(context: ServerContext) -> dict:
    return {"schedules": ScheduleStore.Load(context.dataDir)}


def _Sanitized(raw: object) -> dict | None:
    raw = ScheduleStore.Upgraded(raw)
    if (not isinstance(raw, dict)) or (not isinstance(raw.get("id"), str)) or (raw["id"] == ""):
        return None
    steps = raw.get("steps") if isinstance(raw.get("steps"), list) else []
    days = raw.get("days") if isinstance(raw.get("days"), list) else []
    return {"id": raw["id"], "clientId": raw["clientId"] if isinstance(raw.get("clientId"), str) else "",
            "steps": [step for step in steps if isinstance(step, dict)],
            "at": ScheduleStore.NormalizeAt(raw.get("at")) or "",
            "days": [day for day in days if IsInt(day) and (0 <= day <= ScheduleStore.LAST_DAY)],
            "wake": bool(raw.get("wake", True)), "enabled": bool(raw.get("enabled", True))}


def _Rejection(schedule: dict) -> str | None:
    """Why the schedule routes would refuse this one, or None."""
    if not schedule["at"]:
        return "has no valid HH:MM time, so it could never fire"
    if not schedule["steps"]:
        return "has nothing to run"
    macros = ScheduleStore.MacroModes(schedule["steps"])
    if macros:
        return f"runs {', '.join(macros)}, which needs the game already open and can't be scheduled"
    return None


def Apply(context: ServerContext, section: dict, dryRun: bool) -> tuple[dict, list[str]]:
    schedules, warnings = [], []
    for raw in section.get("schedules") or []:
        schedule = _Sanitized(raw)
        if schedule is None:
            continue
        why = _Rejection(schedule)
        if why:
            warnings.append(f"schedule {schedule['id']!r} skipped: it {why}")
            continue
        schedules.append(schedule)
    known = {client["clientId"] for client in context.registry.List()}
    warnings += [f"schedule {schedule['id']!r} targets client {schedule['clientId']!r}, which isn't currently "
                 "known to this manager"
                 for schedule in schedules if schedule["clientId"] and (schedule["clientId"] not in known)]
    if not dryRun:
        # or a route mid-edit writes its older snapshot over the restore
        with ScheduleStore.LOCK:
            ScheduleStore.Save(context.dataDir, schedules)
    return {"set": len(schedules)}, warnings

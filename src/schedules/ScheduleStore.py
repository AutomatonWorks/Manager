"""Stored daily schedules (the storage half of Ultra's manager/scheduler.py): schedules.json in the data folder.

  [{"id": <hex>, "clientId": <id>, "steps": [<step>, ...], "at": "HH:MM", "days": [0..6], "wake": bool,
    "enabled": bool}]
  steps: the dashboard's run steps (routes.Commands), dispatched as one run.
  days: weekday numbers, 0 = Monday; [] = every day. "at" is the manager's local time.

A schedule is a run dispatched at a time: the same steps the dashboard's Run sends.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

from automaton_manager.shared.AtomicFile import WriteTextAtomic

FILE_NAME = "schedules.json"
LAST_HOUR = 23
LAST_MINUTE = 59
LAST_DAY = 6

# held across every load -> save of schedules.json
LOCK = threading.Lock()


def NormalizeAt(value: object) -> str | None:
    """Zero-padded "HH:MM" as the scheduler compares it (seconds dropped), or None if it isn't a time."""
    parts = str(value or "").strip().split(":")
    if (len(parts) not in (2, 3)) or not all(part.isdigit() and (len(part) <= 2) for part in parts):
        return None
    hour, minute = int(parts[0]), int(parts[1])
    if (hour > LAST_HOUR) or (minute > LAST_MINUTE) or ((len(parts) == 3) and (int(parts[2]) > LAST_MINUTE)):
        return None
    return f"{hour:02d}:{minute:02d}"


def ValidDays(days: object) -> bool:
    """Weekday ints 0=Mon..6=Sun ([] = every day)."""
    return isinstance(days, list) and all(
        isinstance(day, int) and (not isinstance(day, bool)) and (0 <= day <= LAST_DAY) for day in days)


def MacroModes(steps: list) -> list[str]:
    """The macro steps of a schedule, as "macro:<id>", if any.

    A macro drives an already-open game (the automaton skips the launch), which a schedule firing hours later at a
    just-woken machine cannot promise. The dashboard keeps macros out of schedules; the schedule routes and the backup
    restore refuse them anyway, for an old tab, a script, or a hand-edited bundle.
    """
    return [f"macro:{step['macro']}" for step in steps if isinstance(step, dict) and ("macro" in step)]


def Upgraded(schedule: object) -> object:
    """A schedule stored before runs were folded into one (an "action" of run or run_queue with its "data") as the
    step list it ran. Anything else comes back as it is."""
    if (not isinstance(schedule, dict)) or ("steps" in schedule) or ("data" not in schedule):
        return schedule
    upgraded = {key: value for key, value in schedule.items() if key not in ("action", "data")}
    data = schedule["data"] if isinstance(schedule["data"], dict) else {}
    queue = data.get("queue")
    upgraded["steps"] = queue if ((schedule.get("action") == "run_queue") and isinstance(queue, list)) else [data]
    return upgraded


def _Path(dataDir: Path) -> Path:
    return dataDir / FILE_NAME


def Load(dataDir: Path) -> list:
    """What the file holds; [] when it is missing or unreadable. Not checked further: the scheduler skips a
    hand-edited entry it cannot use."""
    try:
        schedules = json.loads(_Path(dataDir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [Upgraded(schedule) for schedule in schedules] if isinstance(schedules, list) else schedules


def Save(dataDir: Path, schedules: list) -> None:
    WriteTextAtomic(_Path(dataDir), json.dumps(schedules, indent=2) + "\n")

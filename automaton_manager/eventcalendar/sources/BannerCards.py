"""What a game's banner card shows now, from the phases its sources gave: the banners running, and who comes next.

A phase is {version, name, start_time, end_time, server_fields, characters: {five, four}, weapons: {five, four}}: name
only for a special banner, times None while nobody has dated them. The AutomatonWorks API comes first, since Ennead
misnames ZZZ's W-Engines; Ennead covers what the API does not have.
"""

from __future__ import annotations

from automaton_manager.eventcalendar.sources import SourceSwitches
from automaton_manager.eventcalendar.sources.SourceSwitches import SOURCE_AUTOMATONWORKS, SOURCE_ENNEAD

PHASES_OF_SOURCE = ((SOURCE_AUTOMATONWORKS, "aw_banner_phases"), (SOURCE_ENNEAD, "banner_phases"))


def _IsRunning(phase: dict, now: float) -> bool:
    start, end = phase["start_time"], phase["end_time"]
    return (start is not None) and (start <= now) and ((end is None) or (now < end))


def _IsAnnounced(phase: dict, now: float) -> bool:
    start = phase["start_time"]
    return (start is None) or (start > now)


def _Names(phases: list[dict], kind: str, tier: str) -> list[str]:
    return list(dict.fromkeys(name for phase in phases for name in phase[kind][tier]))


def _Window(phases: list[dict]) -> tuple[int | None, int | None]:
    """The first start and the earliest end."""
    starts = [phase["start_time"] for phase in phases]
    ends = [phase["end_time"] for phase in phases if phase["end_time"] is not None]
    return min(starts, default=None), min(ends, default=None)


def _Spans(characters: list[dict], weapons: list[dict], special: dict | None) -> list[dict]:
    """The month calendar's bars. Characters and weapons usually share one window, shown once."""
    characterWindow, weaponWindow = _Window(characters), _Window(weapons)
    windows = [("Limited banner", characterWindow if characters else weaponWindow)]
    if characters and (weaponWindow != characterWindow):
        windows.append(("Weapon banner", weaponWindow))
    if special:
        windows.append((special["name"], (special["start_time"], special["end_time"])))
    return [{"name": name, "start_time": start, "end_time": end} for name, (start, end) in windows if start and end]


def _Special(phase: dict | None) -> dict | None:
    if phase is None:
        return None
    return {"name": phase["name"], "end_time": phase["end_time"], "characters": phase["characters"]["five"],
            "weapons": phase["weapons"]["five"]}


def _Running(phases: list[dict], now: float) -> dict | None:
    # those that run longest surface first
    running = sorted((phase for phase in phases if _IsRunning(phase, now)),
                     key=lambda phase: phase["end_time"] or float("inf"), reverse=True)
    if not running:
        return None
    limited = [phase for phase in running if phase["name"] is None]
    special = next((phase for phase in running if phase["name"] is not None), None)
    characters = [phase for phase in limited if phase["characters"]["five"]]
    weapons = [phase for phase in limited if phase["weapons"]["five"]]
    return {"version": next((phase["version"] for phase in running if phase["version"]), ""),
            "end_time": _Window(characters)[1] or _Window(weapons)[1],
            "characters": {"five": _Names(limited, "characters", "five"),
                           "four": _Names(limited, "characters", "four")},
            "weapons": {"five": _Names(limited, "weapons", "five")},
            "special": _Special(special),
            "calendar": _Spans(characters, weapons, special)}


def _Next(phases: list[dict], now: float) -> dict | None:
    """Who comes with the nearest announced phase; one without dates only when nothing dated is announced."""
    announced = [phase for phase in phases if (phase["name"] is None) and _IsAnnounced(phase, now)
                 and (phase["characters"]["five"] or phase["weapons"]["five"])]
    if not announced:
        return None
    start = min((phase["start_time"] for phase in announced if phase["start_time"] is not None), default=None)
    nearest = [phase for phase in announced if phase["start_time"] == start]
    return {"version": next((phase["version"] for phase in nearest if phase["version"]), ""), "start_time": start,
            "characters": {"five": _Names(nearest, "characters", "five"),
                           "four": _Names(nearest, "characters", "four")},
            "weapons": {"five": _Names(nearest, "weapons", "five")}}


NOTHING_RUNNING = {"version": "", "end_time": None, "characters": {"five": [], "four": []}, "weapons": {"five": []},
                   "special": None, "calendar": []}


def CardFor(entry: dict, switches: dict[str, bool], now: float) -> dict | None:
    """None with nothing running or announced."""
    sources = [entry[field] for source, field in PHASES_OF_SOURCE if SourceSwitches.IsOn(switches, source)]
    running = next((card for card in (_Running(phases, now) for phases in sources) if card), None)
    upcoming = next((card for card in (_Next(phases, now) for phases in sources) if card), None)
    if (running is None) and (upcoming is None):
        return None
    return {**(running or NOTHING_RUNNING), "next": upcoming}

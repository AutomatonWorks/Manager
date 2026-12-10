"""The HSR preset picker's Trailblaze Power and Echo of War attempts from the HoYoLAB notes the poller already
fetched; like ZZZ's NotesPrefill, it never fetches on its own."""

from __future__ import annotations

from automaton_manager.hoyolab.NoteCards import NotesOfGame
from automaton_manager.hoyolab.NotesPayload import StaleLabel

GAME_KEY = "hsr"


def Prefill(result: dict, now: float | None = None) -> dict:
    """{"available": False} without an HSR note, else the Trailblaze Power, the Echo of War attempts left this week
    and "stale" (when a cached note was fetched, None for a live one). With several HSR cards, the first account's
    is read."""
    note = next(iter(NotesOfGame(result, GAME_KEY)), None)
    if (note is None) or ("data" not in note):
        return {"available": False}
    data = note["data"]
    return {
        "available": True,
        "powerCurrent": data.get("current_stamina", 0),
        "powerMax": data.get("max_stamina", 0),
        "echoLeft": data.get("weekly_cocoon_cnt", 0),
        "stale": StaleLabel(note["stale"], now) if ("stale" in note) else None,
    }

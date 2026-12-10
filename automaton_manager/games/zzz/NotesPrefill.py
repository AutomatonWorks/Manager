"""The stage modal's battery and "coffee already claimed" from the HoYoLAB notes the poller already fetched (Ultra's
games/zzz/prefill.py). It never fetches on its own: a second fetch would only add HoYoLAB rate-limit pressure.
"""

from __future__ import annotations

from automaton_manager.hoyolab.NoteCards import NotesOfGame
from automaton_manager.hoyolab.NoteLines import ZzzDailiesDone
from automaton_manager.hoyolab.NotesPayload import StaleLabel

GAME_KEY = "zzz"


def Prefill(result: dict, now: float | None = None) -> dict:
    """{"available": False} when the poll has no ZZZ note (no account for it, muted, or never fetched): the modal
    then asks for the amount instead of guessing. Otherwise the battery, whether today's dailies (and so the coffee)
    are done, and "stale": when a cached note was fetched, None for a live one, because an hours-old battery would
    run the wrong amount. With several ZZZ cards, the first account's is read."""
    note = next(iter(NotesOfGame(result, GAME_KEY)), None)
    if (note is None) or ("data" not in note):
        return {"available": False}
    data = note["data"]
    energy = data.get("energy", {}).get("progress", {})
    return {
        "available": True,
        "batteryCurrent": energy.get("current", 0),
        "batteryMax": energy.get("max", 0),
        "dailiesDone": ZzzDailiesDone(data),
        "stale": StaleLabel(note["stale"], now) if ("stale" in note) else None,
    }

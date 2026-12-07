"""The player's game mute (WireProtocol.COMMAND {"order": "gameAudio"}): reads or sets the game's mute in this PC's
volume mixer (windows.GameAudio). It works whenever the game runs, the automaton open or not."""

from __future__ import annotations

import logging
from types import SimpleNamespace

from automaton_manager.agent import GamePresence
from automaton_manager.agent.LocalAutomatons import LocalAutomatons
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

log = logging.getLogger("automaton_manager.agent")


def GameAudio(platform: SimpleNamespace, automatons: LocalAutomatons, name: str, mute: bool | None) -> dict:
    """{"ok": true, "muted": true | false | null}: null while the game is closed or has no entry in the mixer.
    `mute` None only reads the state."""
    automaton = automatons.Lookup(name)
    if automaton is None:
        return {"ok": False, "error": "failed", "detail": f"unknown automaton '{name}'"}
    image = GamePresence.GameImage(automaton)
    pids = platform.PidsByName(image) if image else set()
    if not pids:
        return {"ok": True, "muted": None}
    if mute is None:
        return {"ok": True, "muted": platform.GameMuted(pids)}
    muted = platform.SetGameMuted(pids, mute)
    if muted is not None:
        log.info("Game %s from the manager.", "muted" if muted else "unmuted", extra=SHOWN_IN_WINDOW)
    return {"ok": True, "muted": muted}

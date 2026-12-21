"""The player's game mute (WireProtocol.COMMAND {"order": "gameAudio"}): reads or sets the game's mute in this PC's
volume mixer (windows.GameAudio). It works whenever the game runs, the automaton open or not. No automaton named
means the game in front, the one the player's stream shows (video.CaptureTargets.FindWindow)."""

from __future__ import annotations

import logging
from types import SimpleNamespace

from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.games import GamePresence
from automaton_manager.agent.video.CaptureTargets import FindWindow
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

log = logging.getLogger("automaton_manager.agent")


def GameAudio(platform: SimpleNamespace, automatons: LocalAutomatons, name: str, mute: bool | None) -> dict:
    """{"ok": true, "muted": true | false | null}: null while the game is closed or has no entry in the mixer, or
    with no automaton named, while no game shows. `mute` None only reads the state."""
    if name:
        automaton = automatons.Lookup(name)
        if automaton is None:
            return {"ok": False, "error": "failed", "detail": f"unknown automaton '{name}'"}
        image = GamePresence.GameImage(automaton)
    else:
        image = _FrontImage(platform, automatons)
    pids = platform.PidsByName(image) if image else set()
    if not pids:
        return {"ok": True, "muted": None}
    if mute is None:
        return {"ok": True, "muted": platform.GameMuted(pids)}
    muted = platform.SetGameMuted(pids, mute)
    if muted is not None:
        log.info("Game %s from the manager.", "muted" if muted else "unmuted", extra=SHOWN_IN_WINDOW)
    return {"ok": True, "muted": muted}


def _FrontImage(platform: SimpleNamespace, automatons: LocalAutomatons) -> str:
    """The exe name of the game whose window the stream shows, "" when none does."""
    images = tuple(image for automaton in automatons.automatons if (image := GamePresence.GameImage(automaton)))
    hwnd = FindWindow(platform, images)
    if hwnd is None:
        return ""
    return next((image for image in images if any((window.hwnd == hwnd) for window in platform.WindowsByProcess(image))),
                "")

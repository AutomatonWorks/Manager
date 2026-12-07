"""What a run does to a game window (Ultra's _finish_window and _handle_stall_window in client/orchestrator.py, and
_close_games in gui/mixins/manager_commands.py), through the agent's platform.

After a normal finish the automaton process is never killed: the automaton launched the game, so the game is its
child, and killing the automaton took the game (and the focus) with it. A run that was given up on loses both.
"""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace

from automaton_manager.agent import GamePresence
from automaton_manager.agent.LocalAutomatons import LocalAutomaton, LocalAutomatons
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

LogFn = Callable[[str], None]


def _ConfiguredAction(action: str, lastEnd: dict | None, info: LogFn) -> None:
    # The configured finish action wins, always. The automaton can still ASK for another in its end screen, and
    # used to get it: one of the ways a run set to minimize ended up closing the game.
    asked = str((lastEnd or {}).get("action") or "").casefold()
    if asked and (asked != action):
        info(f"finish action: {action} (configured on_finish); "
             f"the automaton asked for {asked} in its status file - ignored")
    else:
        info(f"finish action: {action} (configured on_finish)")


def FinishGame(platform: SimpleNamespace, automaton: LocalAutomaton, action: str, lastEnd: dict | None,
               info: LogFn) -> str:
    """Minimizes or closes the game after a clean finish; a problem string when anything is off (the run halts)."""
    _ConfiguredAction(action, lastEnd, info)
    if action == "sleep":
        info("on_finish=sleep: putting the PC to sleep.")
        platform.PowerAction("sleep")
        return ""
    if action == "none":
        info("on_finish=none: leaving the game window as-is.")
        return ""
    image = GamePresence.GameImage(automaton)
    if not image:
        return "couldn't determine the game exe from the automaton's settings"
    # by process: the window title need not match the exe ("Genshin Impact")
    windows = platform.WindowsByProcess(image)
    if not windows:
        return f"reached EndScreen but found no window of {image} to {action}"
    stillRunning = []
    for window in windows:
        if action == "close":
            info(f"Force-closing '{window.title}' (pid {window.pid})...")
            if not platform.ForceCloseGame(window):
                stillRunning.append(f"'{window.title}' (pid {window.pid})")
        else:
            platform.MinimizeWindow(window.hwnd)
            info(f"Minimized '{window.title}'.")
    if stillRunning:
        return f"couldn't close {', '.join(stillRunning)}: it is still running after a hard kill"
    return ""


def KillAbandonedRun(platform: SimpleNamespace, automaton: LocalAutomaton, reason: str, info: LogFn,
                     warn: LogFn) -> None:
    """The run was given up on (stalled, or past the run time limit): its game and the automaton driving it are
    killed, so the next step starts clean. `reason` starts each log line."""
    image = GamePresence.GameImage(automaton)
    if image:
        for window in platform.WindowsByProcess(image):
            info(f"{reason}; force-closing '{window.title}' (pid {window.pid})...")
            platform.ForceCloseGame(window)
        platform.KillProcessesByName(image)
    else:
        warn(f"{reason}, and no game exe is known; only the automaton is closed.")
    info(f"{reason}; closing {automaton.exe.name}.")
    platform.KillProcessesByName(automaton.exe.name)


def CloseGames(platform: SimpleNamespace, automatons: LocalAutomatons, name: str | None, log) -> dict:
    """Closes the game of the named automaton, or of every one whose game runs. A kill is verified, not assumed:
    HoYoverse's anti-cheat driver (mhyprot2) can block TerminateProcess even from an elevated caller."""
    closed, stuck = [], []
    for automaton in automatons.automatons:
        if (name is not None) and (automaton.automatonId != name):
            continue
        image = GamePresence.GameImage(automaton)
        if (not image) or (not platform.AnyProcessByName(image)):
            continue
        for window in platform.WindowsByProcess(image):
            platform.ForceCloseGame(window)
        platform.KillProcessesByName(image)
        (stuck if platform.AnyProcessByName(image) else closed).append(automaton.automatonId)
    if closed:
        log.info("Manager command closed game(s): %s", ", ".join(closed), extra=SHOWN_IN_WINDOW)
    if stuck:
        log.warning("Manager command could not close: %s (try using the task manager or reboot)", ", ".join(stuck))
    if (not closed) and (not stuck):
        log.info("Manager close_game: no matching game was running.", extra=SHOWN_IN_WINDOW)
    if stuck:
        return {"ok": False, "closed": closed, "error": "failed",
                "detail": f"{', '.join(stuck)} process could not be terminated (try using the task manager or reboot)"}
    return {"ok": True, "closed": closed}

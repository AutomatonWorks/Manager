"""What a run does to a game window (Ultra's _finish_window and _handle_stall_window in client/orchestrator.py, and
_close_games in gui/mixins/manager_commands.py), through the agent's platform.

After a normal finish the automaton process is never killed: the automaton launched the game, so the game is its
child, and killing the automaton took the game (and the focus) with it. A run that was given up on loses its
automaton, and its game only when the step's finish action would have closed it anyway.
"""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace

from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomaton, LocalAutomatons
from automaton_manager.agent.games import GamePresence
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
    """Minimizes or closes the game after a clean finish; a problem string when anything is off (the step fails and
    the queue goes on)."""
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
    if action == "close":
        if not platform.AnyProcessByName(image):
            return f"reached EndScreen but {image} is not running, nothing to close"
        return CloseGame(platform, image, info)
    # by process: the window title need not match the exe ("Genshin Impact")
    windows = platform.WindowsByProcess(image)
    if not windows:
        return f"reached EndScreen but found no window of {image} to minimize"
    for window in windows:
        platform.MinimizeWindow(window.hwnd)
        info(f"Minimized '{window.title}'.")
    return ""


def CloseGame(platform: SimpleNamespace, image: str, info: LogFn) -> str:
    """Closes every window of the game, then kills what is left of it, a hung process without a window included. Why it
    is still running, "" when it closed."""
    for window in platform.WindowsByProcess(image):
        info(f"Force-closing '{window.title}' (pid {window.pid})...")
        platform.ForceCloseGame(window)
    platform.KillProcessesByName(image)
    return _Survivors(platform, image)


def _Survivors(platform: SimpleNamespace, image: str) -> str:
    """Why a kill did not take, or "" when nothing with that exe runs any more. HoYoverse's anti-cheat driver (mhyprot2)
    can block TerminateProcess even from an elevated caller."""
    survivors = sorted(platform.PidsByName(image))
    if not survivors:
        return ""
    pids = ", ".join(str(pid) for pid in survivors)
    return f"couldn't close {image} (pid {pids}): it is still running after a hard kill"


def KillAbandonedRun(platform: SimpleNamespace, automaton: LocalAutomaton, reason: str, keepGame: bool, info: LogFn,
                     warn: LogFn) -> str:
    """The run was given up on (an error, an exit without end screen, a stall or the run time limit): the automaton
    driving it is killed, so it sends nothing more and the next step starts clean. Its game goes too unless keepGame:
    a step set to do nothing or minimize never has its game closed. `reason` starts each log line. Returns what
    survived the kill, "" when everything that was meant to close did."""
    image = GamePresence.GameImage(automaton)
    problems = []
    if keepGame:
        info(f"{reason}; leaving the game open (on_finish keeps it).")
    elif image:
        for window in platform.WindowsByProcess(image):
            info(f"{reason}; force-closing '{window.title}' (pid {window.pid})...")
            platform.ForceCloseGame(window)
        platform.KillProcessesByName(image)
        problems.append(_Survivors(platform, image))
    else:
        warn(f"{reason}, and no game exe is known; only the automaton is closed.")
    info(f"{reason}; closing {automaton.exe.name}.")
    platform.KillProcessesByName(automaton.exe.name)
    problems.append(_Survivors(platform, automaton.exe.name))
    survived = "; ".join(problem for problem in problems if problem)
    if survived:
        warn(f"{reason}; {survived}")
    return survived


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

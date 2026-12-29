"""Which games are open on this PC, and which of them have no automaton running beside them (the game was started
from HoYoPlay, not through its automaton): Ultra's windows/presence.py, through the agent's platform.

An automaton's game is its conf's [General] game_exe (AutomatonConf): neither the manifest nor the remote API carries
it. Ultra fell back to the window title's stem; the Manager knows no title, so
an automaton without game_exe watches no game.
"""

from __future__ import annotations

import ntpath
from types import SimpleNamespace
from typing import TYPE_CHECKING

from automaton_manager.agent.automatons import AutomatonConf

if TYPE_CHECKING:
    from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomaton

OPEN = "open"
# a game process that owns no window: an anti-cheat or crash handler left behind
STUCK = "stuck"
CLOSED = "closed"


def GameExe(automaton: LocalAutomaton) -> str:
    """The full path of the game exe the automaton launches, or "" when its conf names none."""
    return AutomatonConf.General(automaton, "game_exe")


def GameImage(automaton: LocalAutomaton) -> str:
    """The game's exe name, what its process is called."""
    exe = GameExe(automaton)
    # a forward-slash path (pasted from a URL-style source) must still give the file name
    return ntpath.basename(exe.replace("/", "\\")) if exe else ""


def GameStates(platform: SimpleNamespace, automatons: list[LocalAutomaton]) -> dict[str, str]:
    """{automaton id: open | stuck | closed} for the automatons whose game is known."""
    images = {automaton.automatonId: image for automaton in automatons if (image := GameImage(automaton))}
    if not images:
        return {}
    withProcess = platform.RunningImageNames(images.values())
    withWindow = platform.ImagesWithWindow(images.values())
    states = {}
    for automatonId, image in images.items():
        key = image.casefold()
        if key in withWindow:
            states[automatonId] = OPEN
        elif key in withProcess:
            states[automatonId] = STUCK
        else:
            states[automatonId] = CLOSED
    return states


def _AnswersItsPipe(platform: SimpleNamespace, automaton: LocalAutomaton) -> bool:
    """An automaton run from source is a python process, not its exe, but it opens the same pipe."""
    if automaton.manifest is None:
        return False
    return platform.SendRequest(automaton.manifest.remoteApi.pipe, {"v": 1, "op": "status"}) is not None


def MissingAutomatons(platform: SimpleNamespace, automatons: list[LocalAutomaton], states: dict[str, str]) -> list[str]:
    """The automatons whose game is open (not stuck) while the automaton itself is not running."""
    openOnes = [automaton for automaton in automatons if states.get(automaton.automatonId) == OPEN]
    running = platform.RunningImageNames(automaton.exe.name for automaton in openOnes)
    return [automaton.automatonId for automaton in openOnes
            if (automaton.exe.name.casefold() not in running) and (not _AnswersItsPipe(platform, automaton))]


def StartAutomaton(platform: SimpleNamespace, automaton: LocalAutomaton) -> str:
    """Starts the automaton beside its already open game; "" when it started, else why not. With the game open and
    no remote run asked for, the automaton only arms its hotkeys."""
    name = automaton.automatonId
    if not automaton.exe.is_file():
        return f"executable not found: {automaton.exe}"
    states = GameStates(platform, [automaton])
    if states.get(name) != OPEN:
        return f"{name}'s game isn't open"
    if name not in MissingAutomatons(platform, [automaton], states):
        return f"{name} is already running"
    try:
        platform.StartPlain(str(automaton.exe))
    except OSError as error:
        return f"failed to launch {automaton.exe.name}: {error}"
    return ""

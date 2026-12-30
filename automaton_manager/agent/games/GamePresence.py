"""Which games are open on this PC, and which of them have no automaton running beside them (the game was started
from HoYoPlay, not through its automaton): Ultra's windows/presence.py, through the agent's platform.

An automaton's game is its conf's [General] game_exe (AutomatonConf): neither the manifest nor the remote API carries
it. Ultra fell back to the window title's stem; the Manager knows no title, so
an automaton without game_exe watches no game.
"""

from __future__ import annotations

import ntpath
from dataclasses import dataclass
from types import SimpleNamespace
from typing import TYPE_CHECKING

from automaton_manager.agent.automatons.AutomatonConf import GameExe

if TYPE_CHECKING:
    from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomaton

OPEN = "open"
# a game process that owns no window: an anti-cheat or crash handler left behind
STUCK = "stuck"
CLOSED = "closed"


def GameImage(automaton: LocalAutomaton) -> str:
    """The game's exe name, what its process is called."""
    return _Image(GameExe(automaton))


def _Image(exe: str) -> str:
    # a forward-slash path (pasted from a URL-style source) must still give the file name
    return ntpath.basename(exe.replace("/", "\\")) if exe else ""


@dataclass(frozen=True)
class Presence:
    exe: str
    image: str
    state: str
    automatonRunning: bool


def Inspect(platform: SimpleNamespace, automatons: list[LocalAutomaton]) -> list[Presence]:
    """Resolve paths and process ownership once, so every field describes the same poll."""
    paths = [GameExe(automaton) for automaton in automatons]
    names = platform.NamesByPid() if any(paths) else {}
    running = {name.casefold() for name in names.values()}
    visible = platform.ImagesWithWindow(names) if names else set()
    result = []
    for automaton, path in zip(automatons, paths, strict=True):
        image = _Image(path)
        key = image.casefold()
        state = OPEN if key in visible else (STUCK if key in running else CLOSED)
        result.append(Presence(path, image, state, automaton.exe.name.casefold() in running))
    return result


def _AnswersItsPipe(platform: SimpleNamespace, automaton: LocalAutomaton) -> bool:
    """An automaton run from source is a python process, not its exe, but it opens the same pipe."""
    if automaton.manifest is None:
        return False
    return platform.SendRequest(automaton.manifest.remoteApi.pipe, {"v": 1, "op": "status"}) is not None


def StartAutomaton(platform: SimpleNamespace, automaton: LocalAutomaton) -> str:
    """Starts the automaton beside its already open game; "" when it started, else why not. With the game open and
    no remote run asked for, the automaton only arms its hotkeys."""
    name = automaton.automatonId
    if not automaton.exe.is_file():
        return f"executable not found: {automaton.exe}"
    [game] = Inspect(platform, [automaton])
    if game.state != OPEN:
        return f"{name}'s game isn't open"
    if game.automatonRunning or _AnswersItsPipe(platform, automaton):
        return f"{name} is already running"
    try:
        platform.StartPlain(str(automaton.exe))
    except OSError as error:
        return f"failed to launch {automaton.exe.name}: {error}"
    return ""

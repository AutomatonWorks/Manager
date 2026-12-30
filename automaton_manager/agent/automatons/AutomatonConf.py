"""The values the agent reads from an automaton's own conf (`<dataDir>/<app>.conf`, [General]): game_exe, the game it
launches. Neither the manifest nor the remote API carries it."""

from __future__ import annotations

import configparser
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomaton

SECTION = "General"


def ConfPath(automaton: LocalAutomaton) -> Path | None:
    """The automaton's conf, named after its app; None without a manifest to name it."""
    if automaton.manifest is None:
        return None
    return automaton.dataDir / f"{automaton.manifest.app}.conf"


def GameExe(automaton: LocalAutomaton) -> str:
    """The full game path, refreshed when the conf changes or is replaced."""
    path = ConfPath(automaton)
    if path is None:
        return ""
    try:
        stat = path.stat()
        stamp = (path, stat.st_ino, stat.st_mtime_ns, stat.st_size)
        cached = automaton.gameExeCache
        if (cached is not None) and (cached[0] == stamp):
            return cached[1]
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        with path.open(encoding="utf-8-sig") as handle:
            parser.read_file(handle)
        exe = parser.get(SECTION, "game_exe", fallback="").strip()
        automaton.gameExeCache = (stamp, exe)
        return exe
    except (OSError, configparser.Error, UnicodeDecodeError):
        automaton.gameExeCache = None
        return ""

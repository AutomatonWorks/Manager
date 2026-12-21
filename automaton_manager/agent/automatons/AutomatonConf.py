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


def General(automaton: LocalAutomaton, key: str, default: str = "") -> str:
    """[General] `key` of the automaton's conf, or `default` when it has none (or no conf)."""
    path = ConfPath(automaton)
    if path is None:
        return default
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read(path, encoding="utf-8-sig")
    except (configparser.Error, UnicodeDecodeError):
        return default
    return parser.get(SECTION, key, fallback=default).strip()

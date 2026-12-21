"""This PC's power menu actions for the agent: which ones it can do and doing one. Windows only; anywhere else the
list is empty. The Windows module is imported on use: it loads ctypes WinDLL, and the Linux e2e agent never has it."""

from __future__ import annotations

import sys


def Capabilities() -> list[str]:
    if sys.platform != "win32":
        return []
    from automaton_manager.agent.windows import Power

    return Power.Capabilities()


def Perform(action: str) -> None:
    from automaton_manager.agent.windows import Power

    Power.Perform(action)

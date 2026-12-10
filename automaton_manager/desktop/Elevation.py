"""The desktop client runs elevated (decided for the agent: it starts the automatons, which need admin to send
input to the elevated games). Started without it, it starts itself again as administrator."""

from __future__ import annotations

import ctypes
import subprocess
import sys

SHOW_NORMAL = 1
SHELL_EXECUTE_OK = 32


def IsAdmin() -> bool:
    return bool(ctypes.windll.shell32.IsUserAnAdmin())


def RelaunchElevated(args: list[str]) -> bool:
    """True once the elevated copy started; False when the UAC prompt was declined."""
    if getattr(sys, "frozen", False):
        program, parameters = sys.executable, args
    else:
        program, parameters = sys.executable, ["-m", "automaton_manager", *args]
    result = ctypes.windll.shell32.ShellExecuteW(None, "runas", program, subprocess.list2cmdline(parameters),
                                                 None, SHOW_NORMAL)
    return result > SHELL_EXECUTE_OK

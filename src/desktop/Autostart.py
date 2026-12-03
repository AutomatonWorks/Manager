"""Start with Windows: a logon task in the Task Scheduler that starts the desktop client elevated (the agent runs
elevated so the automatons it starts can send input to the elevated games without a UAC prompt). Its own task
name, so it never replaces the old Ultra's "AutomatonManager" task."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

TASK_NAME = "AutomatonWorksManager"
NO_WINDOW = 0x08000000


def Command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" desktop --minimized'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pythonw}" -m automaton_manager desktop --minimized'


def _Schtasks(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["schtasks", *args], capture_output=True, text=True, creationflags=NO_WINDOW, check=False)


def IsEnabled() -> bool:
    return _Schtasks("/Query", "/TN", TASK_NAME).returncode == 0


def Enable() -> str:
    """"" once the task is in place, else schtasks' own reason."""
    result = _Schtasks("/Create", "/F", "/TN", TASK_NAME, "/SC", "ONLOGON", "/RL", "HIGHEST", "/TR", Command())
    return "" if (result.returncode == 0) else result.stderr.strip()


def Disable() -> str:
    result = _Schtasks("/Delete", "/F", "/TN", TASK_NAME)
    return "" if (result.returncode == 0) else result.stderr.strip()

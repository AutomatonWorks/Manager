"""The PC's power actions after a run (Ultra's winutil.power_action and power_capabilities)."""

from __future__ import annotations

import ctypes
import subprocess
from ctypes import wintypes

_powrprof = ctypes.WinDLL("powrprof", use_last_error=True)
_powrprof.SetSuspendState.argtypes = [wintypes.BOOL, wintypes.BOOL, wintypes.BOOL]


def PowerCapabilities() -> dict[str, bool]:
    """Which power modes this PC supports: many ship with hibernate off (powercfg /h off) or without S3 sleep."""
    return {"sleep": bool(_powrprof.IsPwrSuspendAllowed()), "hibernate": bool(_powrprof.IsPwrHibernateAllowed()),
            "shutdown": True}


def PowerAction(mode: str) -> None:
    """sleep, hibernate or shutdown; "disable" does nothing."""
    if mode == "shutdown":
        subprocess.run(["shutdown", "/s", "/t", "0"], check=False, creationflags=subprocess.CREATE_NO_WINDOW)
        return
    if mode in ("sleep", "hibernate"):
        _powrprof.SetSuspendState(1 if (mode == "hibernate") else 0, 1, 0)

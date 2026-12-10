"""The PC's power action a step can end with (Ultra's winutil.power_action): the "sleep" end action."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

_powrprof = ctypes.WinDLL("powrprof", use_last_error=True)
_powrprof.SetSuspendState.argtypes = [wintypes.BOOL, wintypes.BOOL, wintypes.BOOL]


def PowerAction(mode: str) -> None:
    """Only "sleep" does anything."""
    if mode == "sleep":
        _powrprof.SetSuspendState(0, 1, 0)

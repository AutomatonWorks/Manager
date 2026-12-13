"""The PC's power actions: the "sleep" end action a step can finish with (Ultra's winutil.power_action) and the
dashboard's power menu (sleep, hibernate, shut down, restart)."""

from __future__ import annotations

import ctypes
import subprocess
from ctypes import wintypes

_powrprof = ctypes.WinDLL("powrprof", use_last_error=True)
_powrprof.SetSuspendState.argtypes = [wintypes.BOOL, wintypes.BOOL, wintypes.BOOL]


class SystemPowerCapabilities(ctypes.Structure):
    """SYSTEM_POWER_CAPABILITIES up to HiberFilePresent, then room for the rest: the call writes the whole struct
    (76 bytes), so a short buffer would be overrun."""

    _fields_ = [
        ("PowerButtonPresent", ctypes.c_ubyte), ("SleepButtonPresent", ctypes.c_ubyte), ("LidPresent", ctypes.c_ubyte),
        ("SystemS1", ctypes.c_ubyte), ("SystemS2", ctypes.c_ubyte), ("SystemS3", ctypes.c_ubyte),
        ("SystemS4", ctypes.c_ubyte), ("SystemS5", ctypes.c_ubyte), ("HiberFilePresent", ctypes.c_ubyte),
        ("rest", ctypes.c_ubyte * 128),
    ]


_powrprof.GetPwrCapabilities.argtypes = [ctypes.POINTER(SystemPowerCapabilities)]
_powrprof.GetPwrCapabilities.restype = wintypes.BOOLEAN

_SHUTDOWN_EXE = "shutdown.exe"
_SHUTDOWN_ARGS = {"shutdown": "/s", "restart": "/r"}


def Capabilities() -> list[str]:
    """The power actions this PC can do, in the menu's order. Shut down and restart always; sleep when any of S1-S3
    is available; hibernate when S4 is and the hibernation file exists."""
    caps = SystemPowerCapabilities()
    if not _powrprof.GetPwrCapabilities(ctypes.byref(caps)):
        return ["shutdown", "restart"]
    actions = []
    if caps.SystemS1 or caps.SystemS2 or caps.SystemS3:
        actions.append("sleep")
    if caps.SystemS4 and caps.HiberFilePresent:
        actions.append("hibernate")
    return actions + ["shutdown", "restart"]


def PowerAction(mode: str) -> None:
    """The end-of-queue action: only "sleep" does anything."""
    if mode == "sleep":
        _powrprof.SetSuspendState(0, 1, 0)


def Perform(action: str) -> None:
    """Does a power action now; the caller has checked it is one of Capabilities()."""
    if action == "sleep":
        _powrprof.SetSuspendState(0, 1, 0)
    elif action == "hibernate":
        _powrprof.SetSuspendState(1, 1, 0)
    elif action in _SHUTDOWN_ARGS:
        subprocess.run([_SHUTDOWN_EXE, _SHUTDOWN_ARGS[action], "/f", "/t", "0"], check=False,
                       creationflags=subprocess.CREATE_NO_WINDOW)

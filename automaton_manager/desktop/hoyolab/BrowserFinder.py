"""Finds an installed Chromium browser for the HoYoLAB login window (Ultra's windows/browser.py)."""

from __future__ import annotations

import winreg
from pathlib import Path

# tried in this order
BROWSERS = ("brave.exe", "chrome.exe", "msedge.exe")
APP_PATHS = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"

# per-user installs first, then the machine in both registry views: the Edge installer is 32-bit and registers under
# the 32-bit one
_REGISTRY_VIEWS = (
    (winreg.HKEY_CURRENT_USER, 0),
    (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY),
    (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
)


def FindChromium() -> Path | None:
    for exe in BROWSERS:
        path = _RegisteredPath(exe)
        if path is not None:
            return path
    return None


def _RegisteredPath(exe: str) -> Path | None:
    """The path the installer put under App Paths, the same lookup "start chrome" does."""
    for hive, view in _REGISTRY_VIEWS:
        try:
            with winreg.OpenKey(hive, rf"{APP_PATHS}\{exe}", 0, winreg.KEY_READ | view) as key:
                value, kind = winreg.QueryValueEx(key, "")
        except OSError:
            continue
        if kind == winreg.REG_EXPAND_SZ:
            value = winreg.ExpandEnvironmentStrings(value)
        path = Path(value.strip('"'))
        if path.is_file():
            return path
    return None

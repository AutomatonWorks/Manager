"""Game windows for the run engine (Ultra's windows/winutil.py): find them by the process that owns them, minimize,
ask whether they still pump messages, and close a game for real."""

from __future__ import annotations

import ctypes
import time
from ctypes import wintypes
from dataclasses import dataclass

from automaton_manager.agent.windows import Processes

SW_MINIMIZE = 6
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79
WM_CLOSE = 0x0010
CLOSE_GRACE_SECONDS = 6.0
CLOSE_POLL_SECONDS = 0.3

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_user32.EnumWindows.argtypes = [_EnumWindowsProc, wintypes.LPARAM]
_user32.EnumWindows.restype = wintypes.BOOL
_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.IsHungAppWindow.argtypes = [wintypes.HWND]
_user32.IsHungAppWindow.restype = wintypes.BOOL
_user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
_user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_user32.IsIconic.argtypes = [wintypes.HWND]
_user32.IsIconic.restype = wintypes.BOOL
_user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
_user32.GetWindowRect.restype = wintypes.BOOL
_user32.GetSystemMetrics.argtypes = [ctypes.c_int]


@dataclass(frozen=True)
class GameWindow:
    hwnd: int
    title: str
    pid: int


def _WindowTitle(hwnd) -> str:
    length = _user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(length + 1)
    _user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def _WindowPid(hwnd) -> int:
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _VisibleWindows() -> list[GameWindow]:
    """Every visible top-level window with a title. A minimized window is still visible: SW_MINIMIZE does not clear
    WS_VISIBLE, only hiding does."""
    found: list[GameWindow] = []

    def Callback(hwnd, _lparam):
        if _user32.IsWindowVisible(hwnd):
            title = _WindowTitle(hwnd)
            if title:
                found.append(GameWindow(hwnd, title, _WindowPid(hwnd)))
        return True

    _user32.EnumWindows(_EnumWindowsProc(Callback), 0)
    return found


def WindowsByProcess(imageName: str) -> list[GameWindow]:
    """Every visible window owned by a process with this exe name. Safer than title matching for destructive
    actions: a browser tab or Explorer window titled like the game cannot match."""
    target = imageName.casefold()
    names = Processes.NamesByPid()
    return [window for window in _VisibleWindows() if names.get(window.pid, "").casefold() == target]


def ImagesWithWindow(imageNames) -> set[str]:
    """Casefolded subset of `imageNames` owning at least one visible window, in one pass. Stricter than a process
    check: a process left behind without a window (Processes.RunningImageNames) is not the game being open."""
    targets = {name.casefold() for name in imageNames if name}
    if not targets:
        return set()
    names = Processes.NamesByPid()
    owners = {names.get(window.pid, "").casefold() for window in _VisibleWindows()}
    return owners & targets


def MinimizeWindow(hwnd: int) -> None:
    _user32.ShowWindow(hwnd, SW_MINIMIZE)


def IsWindowMinimized(hwnd: int) -> bool:
    return bool(_user32.IsIconic(hwnd))


def WindowRect(hwnd: int) -> tuple[int, int, int, int] | None:
    """(left, top, right, bottom) in desktop coordinates, or None when the window is gone."""
    rect = wintypes.RECT()
    if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    return rect.left, rect.top, rect.right, rect.bottom


def VirtualScreenRect() -> tuple[int, int, int, int]:
    """(left, top, right, bottom) of the desktop spanning every monitor."""
    left = _user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    top = _user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    return (left, top, left + _user32.GetSystemMetrics(SM_CXVIRTUALSCREEN),
            top + _user32.GetSystemMetrics(SM_CYVIRTUALSCREEN))


def IsWindowHung(hwnd: int) -> bool:
    """True when the window stopped pumping messages: the check the shell makes before it greys a window out."""
    return bool(_user32.IsHungAppWindow(hwnd))


def ForceCloseGame(window: GameWindow, grace: float = CLOSE_GRACE_SECONDS) -> bool:
    """Asks the game window to close, then kills the process if it lingers. False when it still runs after that."""
    _user32.PostMessageW(window.hwnd, WM_CLOSE, 0, 0)
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        if not Processes.IsAlive(window.pid):
            return True
        time.sleep(CLOSE_POLL_SECONDS)
    return Processes.KillProcessTree(window.pid)

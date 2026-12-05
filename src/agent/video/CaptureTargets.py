"""Where the game window is and which part of the screen a capture takes (Ultra's capture.py find_window and
_ddagrab_target). The Windows calls come in through `platform`, None off Windows: there the window is never found and
the stream shows the placeholder card."""

from __future__ import annotations

import sys
from types import SimpleNamespace

# a window smaller than this isn't streamed
MIN_SIDE = 32

Rect = tuple[int, int, int, int]
# (left, top, width, height)
Region = tuple[int, int, int, int]


def CapturePlatform() -> SimpleNamespace | None:
    if sys.platform != "win32":
        return None
    # imported here: the Windows modules load ctypes.WinDLL, which the Linux agent has not
    from automaton_manager.agent.windows import Dxgi, GameWindows

    return SimpleNamespace(WindowsByProcess=GameWindows.WindowsByProcess,
                           IsWindowMinimized=GameWindows.IsWindowMinimized, WindowRect=GameWindows.WindowRect,
                           MonitorRects=Dxgi.Outputs, VirtualScreenRect=GameWindows.VirtualScreenRect)


def FindWindow(platform: SimpleNamespace | None, image: str) -> int | None:
    """The window of the game's process: its title needn't be the exe's name ("Genshin Impact" belongs to
    GenshinImpact.exe). Minimized windows are skipped: their rect is (-32000, -32000, ...), and a minimized game (the
    normal state after a run with onFinish minimize) gets the placeholder card instead."""
    if (platform is None) or (not image):
        return None
    for window in platform.WindowsByProcess(image):
        if not platform.IsWindowMinimized(window.hwnd):
            return window.hwnd
    return None


def DdagrabTarget(monitors: list[Rect], rect: Rect) -> tuple[int, Region] | None:
    """(monitor index, region on that monitor) for the part of the window on the monitor holding its centre; None
    when Desktop Duplication can't grab that monitor."""
    centreX = (rect[0] + rect[2]) // 2
    centreY = (rect[1] + rect[3]) // 2
    for index, (monitorLeft, monitorTop, monitorRight, monitorBottom) in enumerate(monitors):
        if (monitorLeft <= centreX < monitorRight) and (monitorTop <= centreY < monitorBottom):
            left = max(rect[0], monitorLeft)
            top = max(rect[1], monitorTop)
            width = ((min(rect[2], monitorRight) - left) // 2) * 2
            height = ((min(rect[3], monitorBottom) - top) // 2) * 2
            if (width < MIN_SIDE) or (height < MIN_SIDE):
                return None
            return index, (left - monitorLeft, top - monitorTop, width, height)
    return None


def GdiRegion(screen: Rect, rect: Rect) -> Region | None:
    """The window's part of the desktop, in desktop coordinates: gdigrab refuses an area that leaves the screen, and a
    maximized window reaches a few pixels past it. None when too little of it shows."""
    left = max(rect[0], screen[0])
    top = max(rect[1], screen[1])
    width = ((min(rect[2], screen[2]) - left) // 2) * 2
    height = ((min(rect[3], screen[3]) - top) // 2) * 2
    if (width < MIN_SIDE) or (height < MIN_SIDE):
        return None
    return left, top, width, height

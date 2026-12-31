"""Ask the game window to draw itself. Never fall back to grabbing the desktop."""

from __future__ import annotations

import ctypes
import logging
import threading
from ctypes import wintypes

from automaton_manager.agent.video.CaptureTargets import FindWindow

log = logging.getLogger("automaton_manager.run")


def _Jpeg(hwnd: int) -> bytes:
    import win32gui
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QImage

    _, _, width, height = win32gui.GetClientRect(hwnd)
    if (width <= 0) or (height <= 0):
        return b""
    draw = ctypes.WinDLL("user32").PrintWindow
    draw.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
    draw.restype = wintypes.BOOL
    handle = win32gui.GetDC(hwnd)
    target = win32gui.CreateCompatibleDC(handle)
    bitmap = win32gui.CreateCompatibleBitmap(handle, width, height)
    try:
        previous = win32gui.SelectObject(target, bitmap)
        # PW_CLIENTONLY | PW_RENDERFULLCONTENT
        drawn = draw(hwnd, target, 3)
        win32gui.SelectObject(target, previous)
        if not drawn:
            return b""
        read = ctypes.WinDLL("gdi32").GetBitmapBits
        read.argtypes = [wintypes.HBITMAP, wintypes.LONG, wintypes.LPVOID]
        read.restype = wintypes.LONG
        pixels = ctypes.create_string_buffer(width * height * 4)
        if read(bitmap, len(pixels), pixels) != len(pixels):
            return b""
        image = QImage(pixels.raw, width, height, width * 4, QImage.Format.Format_RGB32)
        output = QBuffer()
        output.open(QIODevice.OpenModeFlag.WriteOnly)
        return bytes(output.data()) if image.save(output, "JPEG", 86) else b""
    finally:
        win32gui.DeleteDC(target)
        win32gui.ReleaseDC(hwnd, handle)
        win32gui.DeleteObject(bitmap)


def Capture(platform, image: str) -> bytes:
    result = []

    def Read() -> None:
        try:
            hwnd = FindWindow(platform, (image,))
            if hwnd:
                result.append(_Jpeg(hwnd))
        except Exception:
            log.warning("Could not capture the game window", exc_info=True)

    # A stalled game may never answer PrintWindow.
    worker = threading.Thread(target=Read, daemon=True, name="error-capture")
    worker.start()
    worker.join(timeout=1.5)
    return result[0] if result else b""

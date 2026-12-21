"""Which window a stream shows and which part of the screen it takes, and what an offer's numbers become."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from automaton_manager.agent.video import StreamSettings
from automaton_manager.agent.video.CaptureTargets import DdagrabTarget, FindWindow, GdiRegion

LEFT_MONITOR = (-1920, 0, 0, 1080)
MAIN_MONITOR = (0, 0, 2560, 1440)


def _Platform(windows: list, minimized: set[int], foreground: int | None = None) -> SimpleNamespace:
    asked = []

    def WindowsByProcess(image: str) -> list:
        asked.append(image)
        return windows

    return SimpleNamespace(WindowsByProcess=WindowsByProcess, IsWindowMinimized=lambda hwnd: hwnd in minimized,
                           ForegroundWindow=lambda: foreground, asked=asked)


def test_TheGameWindowIsFoundByItsProcessSkippingMinimizedOnes():
    # Genshin's window is "Genshin Impact", its exe GenshinImpact.exe: a title search showed the card with the game
    # open
    platform = _Platform([SimpleNamespace(hwnd=1), SimpleNamespace(hwnd=2)], minimized={1})
    assert FindWindow(platform, ("GenshinImpact.exe",)) == 2
    assert platform.asked == ["GenshinImpact.exe"]


def test_TheGameInFrontWinsWhenSeveralAreOpen():
    # a queue minimized ZZZ and opened Genshin: the stream moves to Genshin
    windows = {"ZenlessZoneZero.exe": [SimpleNamespace(hwnd=1)], "GenshinImpact.exe": [SimpleNamespace(hwnd=2)]}
    images = ("ZenlessZoneZero.exe", "GenshinImpact.exe")
    platform = SimpleNamespace(WindowsByProcess=lambda image: windows[image], IsWindowMinimized=lambda hwnd: False,
                               ForegroundWindow=lambda: 2)
    assert FindWindow(platform, images) == 2
    platform.IsWindowMinimized = lambda hwnd: hwnd == 2
    platform.ForegroundWindow = lambda: 99
    # nothing of ours in front: the first game still showing
    assert FindWindow(platform, images) == 1


def test_NoWindowToFind():
    assert FindWindow(_Platform([], set()), ("GenshinImpact.exe",)) is None
    assert FindWindow(_Platform([SimpleNamespace(hwnd=1)], set()), ("",)) is None
    assert FindWindow(_Platform([SimpleNamespace(hwnd=1)], set()), ()) is None
    # off Windows there is no platform: always the card
    assert FindWindow(None, ("GenshinImpact.exe",)) is None


def test_DesktopDuplicationTakesTheMonitorHoldingTheWindowCentre():
    monitors = [MAIN_MONITOR, LEFT_MONITOR]
    assert DdagrabTarget(monitors, (-1500, 100, -500, 701)) == (1, (420, 100, 1000, 600))
    # a maximized window reaches past its monitor: cropped to it
    assert DdagrabTarget(monitors, (-8, -8, 2568, 1448)) == (0, (0, 0, 2560, 1440))


def test_DesktopDuplicationCannotServeEveryWindow():
    # on a monitor of another adapter (not listed), or too little of it on its monitor
    assert DdagrabTarget([MAIN_MONITOR], (-1500, 100, -500, 700)) is None
    assert DdagrabTarget([MAIN_MONITOR], (2540, 100, 2600, 700)) is None


def test_GdiTakesTheWindowsPartOfTheDesktop():
    screen = (0, 0, 2560, 1440)
    assert GdiRegion(screen, (-8, -8, 2568, 1448)) == (0, 0, 2560, 1440)
    assert GdiRegion(screen, (100, 100, 741, 461)) == (100, 100, 640, 360)
    assert GdiRegion(screen, (2550, 100, 2900, 700)) is None


@pytest.mark.parametrize(("offer", "expected"), [
    ({}, (30, 960, 8_000_000)),
    ({"fps": 500, "maxWidth": 1280, "maxBitrate": 900_000_000}, (90, 1280, 100_000_000)),
    ({"fps": -3, "maxWidth": 640, "maxBitrate": 10}, (1, 640, 1_000_000)),
])
def test_AnOffersNumbersAreClampedToWhatTheAgentSends(offer, expected):
    settings = StreamSettings.FromOffer(offer)
    assert (settings.fps, settings.maxWidth, settings.bitrate) == expected


def test_AnOfferWithAWordForANumberIsRefused():
    with pytest.raises(ValueError):
        StreamSettings.FromOffer({"fps": "fast"})


def test_TheStreamSizeKeepsTheWindowsShapeWithEvenSides():
    assert StreamSettings.ScaledSize(1920, 1080, 960) == (960, 540)
    assert StreamSettings.ScaledSize(3440, 1440, 1280) == (1280, 536)
    assert StreamSettings.ScaledSize(641, 361, 1280) == (640, 360)

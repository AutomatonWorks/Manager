"""The capture thread of a video stream (CaptureLoop) through what goes wrong at runtime: a GDI capture that fails for
a while, a Desktop Duplication that cannot start or dies (the 4-session limit), a window that moves, a stop while a
frame is being read. No real screen is touched: the window calls, the capture devices and the encoder are fakes."""

from __future__ import annotations

import logging
import threading
import time
from types import SimpleNamespace

import pytest

from automaton_manager.agent.video import CaptureLoop as CaptureLoopModule
from automaton_manager.agent.video import PlaceholderCard
from automaton_manager.agent.video.CaptureLoop import CaptureLoop
from automaton_manager.agent.video.StreamSettings import StreamSettings
from automaton_manager.agent.video.VideoEncoder import NoEncoder

GAME = "FakeGame.exe"
SCREEN = (0, 0, 1920, 1080)
RECT = (100, 100, 740, 460)
SETTINGS = StreamSettings(fps=30, maxWidth=640, bitrate=1_000_000)


class Sink:
    """What the capture hands on, in order; a fake encoder passes each frame through as its packet."""

    def __init__(self) -> None:
        self.items: list = []
        self._condition = threading.Condition()

    def __call__(self, item) -> None:
        with self._condition:
            self.items.append(item)
            self._condition.notify_all()

    def WaitFor(self, predicate, seconds: float = 3.0) -> bool:
        with self._condition:
            return self._condition.wait_for(lambda: predicate(self.items), seconds)


class FakeEncoder:
    def __init__(self, fps: int, bitrate: int) -> None:
        self.closed = False

    def Encode(self, frame, keyframe: bool) -> list:
        return [frame]

    def Close(self) -> None:
        self.closed = True


class FakeSource:
    def __init__(self, marker: str, failing: bool = False) -> None:
        self.marker = marker
        self.failing = failing
        self.closed = False

    def NextFrame(self) -> str:
        time.sleep(0.01)
        if self.failing:
            raise OSError("Too many open duplication sessions")
        return self.marker

    def Close(self) -> None:
        self.closed = True


def _Platform(rects=None, monitors=(SCREEN,)) -> SimpleNamespace:
    rects = iter(rects) if (rects is not None) else None
    return SimpleNamespace(
        WindowsByProcess=lambda image: [SimpleNamespace(hwnd=1)] if (image == GAME) else [],
        ForegroundWindow=lambda: None,
        IsWindowMinimized=lambda hwnd: False,
        WindowRect=(lambda hwnd: next(rects)) if (rects is not None) else (lambda hwnd: RECT),
        MonitorRects=lambda: list(monitors), VirtualScreenRect=lambda: SCREEN)


@pytest.fixture(name="fakes")
def FakesFixture(monkeypatch):
    monkeypatch.setattr(CaptureLoopModule, "VideoEncoder", FakeEncoder)
    monkeypatch.setattr(CaptureLoopModule, "RECHECK_SECONDS", 0.05)
    loops = []

    def Start(platform, onGiveUp=lambda reason: None) -> tuple[CaptureLoop, Sink]:
        sink = Sink()
        loop = CaptureLoop((GAME,), SETTINGS, sink, onGiveUp, platform)
        loops.append(loop)
        return loop, sink

    yield Start
    for loop in loops:
        loop.Stop()
        loop.Join(3)


def test_AFailingGdiCaptureIsRetriedAndLoggedOnce(fakes, monkeypatch, caplog):
    attempts = []

    def Gdi(region, fps, size):
        attempts.append(region)
        if len(attempts) <= 3:
            raise OSError("Could not capture the screen")
        return FakeSource("gdi")

    monkeypatch.setattr(CaptureLoopModule, "GdiCapture", Gdi)
    with caplog.at_level(logging.ERROR, logger="automaton_manager.agent"):
        # no monitor for Desktop Duplication: GDI only
        _loop, sink = fakes(_Platform(monitors=()))
        assert sink.WaitFor(lambda items: "gdi" in items)
    assert len([record for record in caplog.records if record.levelno == logging.ERROR]) == 1


def test_ADesktopDuplicationThatCannotStartFallsBackToGdi(fakes, monkeypatch, caplog):
    def Dda(output, region, fps, size):
        raise OSError("Failed to configure the filter graph")

    monkeypatch.setattr(CaptureLoopModule, "DesktopDuplication", Dda)
    monkeypatch.setattr(CaptureLoopModule, "GdiCapture", lambda region, fps, size: FakeSource("gdi"))
    with caplog.at_level(logging.ERROR, logger="automaton_manager.agent"):
        _loop, sink = fakes(_Platform())
        assert sink.WaitFor(lambda items: "gdi" in items)
    assert "using GDI capture" in caplog.text


def test_ADesktopDuplicationThatDiesIsRetriedAfterGdi(fakes, monkeypatch, caplog):
    # what prompted Ultra's retry: "Too many open duplication sessions" once four captures were open, and the
    # stream stayed on GDI for good
    opened = []

    def Dda(output, region, fps, size):
        opened.append(FakeSource("dda", failing=not opened))
        return opened[-1]

    monkeypatch.setattr(CaptureLoopModule, "DesktopDuplication", Dda)
    monkeypatch.setattr(CaptureLoopModule, "GdiCapture", lambda region, fps, size: FakeSource("gdi"))
    monkeypatch.setattr(CaptureLoopModule, "DDA_RETRY_SECONDS", 0.3)
    with caplog.at_level(logging.ERROR, logger="automaton_manager.agent"):
        _loop, sink = fakes(_Platform())
        assert sink.WaitFor(lambda items: "dda" in items, 5)
    assert "gdi" in sink.items
    assert sink.items.index("gdi") < sink.items.index("dda")
    assert opened[0].closed
    assert len([record for record in caplog.records if record.levelno == logging.ERROR]) == 1


def test_AMovedWindowRestartsTheCaptureOnItsNewPlace(fakes, monkeypatch):
    moved = (300, 200, 940, 560)
    opened = []

    def Dda(output, region, fps, size):
        opened.append((region, FakeSource("dda")))
        return opened[-1][1]

    monkeypatch.setattr(CaptureLoopModule, "DesktopDuplication", Dda)
    _loop, sink = fakes(_Platform(rects=[RECT] * 3 + [moved] * 1000))
    assert sink.WaitFor(lambda items: len(opened) >= 2)
    assert [region for region, _source in opened[:2]] == [(100, 100, 640, 360), (300, 200, 640, 360)]
    assert opened[0][1].closed


def test_AWindowWiderThanTheStreamIsScaledDownKeepingItsShape(fakes, monkeypatch):
    sizes = []

    def Dda(output, region, fps, size):
        sizes.append(size)
        return FakeSource("dda")

    monkeypatch.setattr(CaptureLoopModule, "DesktopDuplication", Dda)
    _loop, sink = fakes(_Platform(rects=[(0, 0, 1920, 1080)] * 1000))
    assert sink.WaitFor(lambda items: "dda" in items)
    assert sizes[0] == (640, 360)


def test_StopDoesNotWaitForAFrameInProgress(fakes, monkeypatch):
    reading = threading.Event()
    release = threading.Event()

    class SlowSource(FakeSource):
        def NextFrame(self) -> str:
            reading.set()
            release.wait(5)
            return "late"

    source = SlowSource("slow")
    monkeypatch.setattr(CaptureLoopModule, "DesktopDuplication", lambda output, region, fps, size: source)
    loop, _sink = fakes(_Platform())
    assert reading.wait(3)
    started = time.monotonic()
    loop.Stop()
    assert time.monotonic() - started < 0.5
    release.set()
    loop.Join(3)
    assert not loop.IsRunning()
    assert source.closed


def test_NoWindowSendsThePlaceholderCard(fakes):
    _loop, sink = fakes(None)
    assert sink.WaitFor(lambda items: len(items) >= 1)
    assert (sink.items[0].width, sink.items[0].height) == (PlaceholderCard.WIDTH, PlaceholderCard.HEIGHT)


def test_AMinimizedGameSendsThePlaceholderCard(fakes):
    platform = _Platform()
    platform.IsWindowMinimized = lambda hwnd: True
    _loop, sink = fakes(platform)
    assert sink.WaitFor(lambda items: len(items) >= 1)
    assert sink.items[0].width == PlaceholderCard.WIDTH


def test_AKeyframeRequestReachesTheEncoderOnce(fakes, monkeypatch):
    asked = []

    class RecordingEncoder(FakeEncoder):
        def Encode(self, frame, keyframe: bool) -> list:
            asked.append(keyframe)
            return [frame]

    monkeypatch.setattr(CaptureLoopModule, "VideoEncoder", RecordingEncoder)
    loop, sink = fakes(None)
    assert sink.WaitFor(lambda items: len(items) >= 1)
    loop.RequestKeyframe()
    seen = len(sink.items)
    assert sink.WaitFor(lambda items: len(items) >= seen + 3)
    assert asked.count(True) == 1


def test_WithNoEncoderTheStreamGivesUp(fakes, monkeypatch):
    class Broken(FakeEncoder):
        def Encode(self, frame, keyframe: bool) -> list:
            raise NoEncoder("no H.264 encoder would open")

    monkeypatch.setattr(CaptureLoopModule, "VideoEncoder", Broken)
    reasons = []
    gaveUp = threading.Event()
    loop, _sink = fakes(None, lambda reason: (reasons.append(reason), gaveUp.set()))
    assert gaveUp.wait(3)
    loop.Join(3)
    assert not loop.IsRunning()
    assert "no H.264 encoder" in reasons[0]

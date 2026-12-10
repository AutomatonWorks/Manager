"""The capture thread of one video stream (Ultra's capture.py WindowStream): it follows the game window, captures it
and encodes it to H.264, handing each packet to `onPacket`; the placeholder card while there is no window to show.

Desktop Duplication is used whenever the window sits on a monitor of the first graphics adapter. When it fails (most
often: the 4 sessions Windows allows are taken) GDI takes over and Desktop Duplication is tried again after
DDA_RETRY_SECONDS, doubling up to DDA_RETRY_MAX_SECONDS while it keeps failing. A window that moves or resizes
restarts the capture on its new place.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from types import SimpleNamespace

import av

from automaton_manager.agent.video.CaptureSources import DesktopDuplication, GdiCapture
from automaton_manager.agent.video.CaptureTargets import DdagrabTarget, FindWindow, GdiRegion, Rect
from automaton_manager.agent.video.PlaceholderCard import CardFrame
from automaton_manager.agent.video.StreamSettings import ScaledSize, StreamSettings
from automaton_manager.agent.video.VideoEncoder import NoEncoder, VideoEncoder

# how often the window is looked up and its place checked
RECHECK_SECONDS = 0.5
DDA_RETRY_SECONDS = 2.0
DDA_RETRY_MAX_SECONDS = 30.0
DDA = "desktop duplication"
GDI = "gdi"

log = logging.getLogger("automaton_manager.agent")


class CaptureLoop:
    """Starts at once on a daemon thread. Stop returns at once; the thread closes its capture and encoder and ends on
    its own. `onGiveUp(reason)` is called from the thread when the stream cannot go on (no encoder would open)."""

    def __init__(self, images: tuple[str, ...], settings: StreamSettings, onPacket: Callable[[av.Packet], None],
                 onGiveUp: Callable[[str], None], platform: SimpleNamespace | None) -> None:
        self.images = images
        self.settings = settings
        self._onPacket = onPacket
        self._onGiveUp = onGiveUp
        self._platform = platform
        self._encoder = VideoEncoder(settings.fps, settings.bitrate)
        self._source: DesktopDuplication | GdiCapture | None = None
        self._sourceKey: tuple | None = None
        self._ddaFailing = False
        self._ddaRetryAt = 0.0
        self._ddaBackoff = DDA_RETRY_SECONDS
        # (rect, its ddagrab target), so DXGI is asked only on a move
        self._rectTarget: tuple | None = None
        self._hwnd: int | None = None
        self._nextLookup = 0.0
        self._keyframeLock = threading.Lock()
        self._keyframeWanted = False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._Run, daemon=True, name="video-capture")
        self._thread.start()

    def Stop(self) -> None:
        self._stop.set()

    def RequestKeyframe(self) -> None:
        with self._keyframeLock:
            self._keyframeWanted = True

    def IsRunning(self) -> bool:
        return self._thread.is_alive()

    def Join(self, seconds: float) -> None:
        self._thread.join(seconds)

    def _Run(self) -> None:
        failing = False
        try:
            while not self._stop.is_set():
                try:
                    self._Round()
                    failing = False
                except NoEncoder as error:
                    log.error("video of %r stopped: %s", self.images, error)
                    self._onGiveUp(str(error))
                    return
                except Exception as error:
                    # a locked workstation or a UAC prompt (the secure desktop) fails every grab until it's gone
                    if not failing:
                        log.error("capture of %r failed, retrying: %s", self.images, error)
                    failing = True
                    self._CloseSource()
                    self._stop.wait(RECHECK_SECONDS)
        finally:
            self._CloseSource()
            self._encoder.Close()

    def _Round(self) -> None:
        """Captures for RECHECK_SECONDS, or sends one card frame when there is nothing to capture. The card goes at
        the stream's frame rate too: Media Foundation's software encoder holds back about 16 frames."""
        rect = self._WindowRect()
        source = None if (rect is None) else self._KeepSource(rect)
        if source is None:
            self._CloseSource()
            self._Send(CardFrame())
            self._stop.wait(1.0 / self.settings.fps)
            return
        deadline = time.monotonic() + RECHECK_SECONDS
        while (not self._stop.is_set()) and (time.monotonic() < deadline):
            frame = self._Read(source)
            if frame is None:
                return
            self._Send(frame)

    def _Send(self, frame: av.VideoFrame) -> None:
        with self._keyframeLock:
            keyframe = self._keyframeWanted
            self._keyframeWanted = False
        for packet in self._encoder.Encode(frame, keyframe):
            self._onPacket(packet)

    def _WindowRect(self) -> Rect | None:
        """The game window's rect, or None while there is none to show. The window is looked up again every
        RECHECK_SECONDS, not on every frame: finding it means asking each window's process for its name."""
        now = time.monotonic()
        if now >= self._nextLookup:
            self._hwnd = FindWindow(self._platform, self.images)
            self._nextLookup = now + RECHECK_SECONDS
        if (self._hwnd is None) or self._platform.IsWindowMinimized(self._hwnd):
            return None
        return self._platform.WindowRect(self._hwnd)

    def _KeepSource(self, rect: Rect) -> DesktopDuplication | GdiCapture | None:
        """The capture for where the window is now: Desktop Duplication unless it can't serve it right now, else
        GDI. None when too little of the window is on screen."""
        if time.monotonic() >= self._ddaRetryAt:
            source = self._KeepDesktopDuplication(rect)
            if source is not None:
                return source
        region = GdiRegion(self._platform.VirtualScreenRect(), rect)
        if region is None:
            return None
        if self._sourceKey == (GDI, region):
            return self._source
        size = self._Open((GDI, region), region)
        self._source = GdiCapture(region, self.settings.fps, size)
        self._sourceKey = (GDI, region)
        return self._source

    def _KeepDesktopDuplication(self, rect: Rect) -> DesktopDuplication | None:
        if (self._rectTarget is None) or (self._rectTarget[0] != rect):
            self._rectTarget = (rect, DdagrabTarget(self._platform.MonitorRects(), rect))
        target = self._rectTarget[1]
        if target is None:
            return None
        if self._sourceKey == (DDA, target):
            return self._source
        output, region = target
        size = self._Open((DDA, target), region)
        try:
            self._source = DesktopDuplication(output, region, self.settings.fps, size)
        except Exception as error:
            self._DdaDown(f"could not start: {error}")
            return None
        self._sourceKey = (DDA, target)
        return self._source

    def _Open(self, key: tuple, region: tuple[int, int, int, int]) -> tuple[int, int]:
        """Closes the current capture for a new one at `key`; the new one's frame size."""
        self._CloseSource()
        size = ScaledSize(region[2], region[3], self.settings.maxWidth)
        log.debug("%s capture of %r: %s -> %dx%d @ %d fps", key[0], self.images, key[1], size[0], size[1],
                  self.settings.fps)
        return size

    def _Read(self, source: DesktopDuplication | GdiCapture) -> av.VideoFrame | None:
        """The next frame; None when Desktop Duplication went down (GDI's failures raise)."""
        onDda = self._sourceKey[0] == DDA
        try:
            frame = source.NextFrame()
        except Exception as error:
            if not onDda:
                raise
            self._DdaDown(str(error))
            return None
        if onDda and self._ddaFailing:
            log.debug("desktop duplication capture of %r is back", self.images)
            self._ddaFailing = False
            self._ddaBackoff = DDA_RETRY_SECONDS
        return frame

    def _DdaDown(self, reason: str) -> None:
        """GDI until the next try. Other apps, or the capture this one replaced (still shutting down), give their
        Desktop Duplication sessions back."""
        if not self._ddaFailing:
            log.error("desktop duplication capture of %r failed, using GDI capture until it works again: %s",
                      self.images, reason)
        self._ddaFailing = True
        self._CloseSource()
        self._ddaRetryAt = time.monotonic() + self._ddaBackoff
        self._ddaBackoff = min(DDA_RETRY_MAX_SECONDS, self._ddaBackoff * 2)

    def _CloseSource(self) -> None:
        if self._source is not None:
            self._source.Close()
        self._source = None
        self._sourceKey = None

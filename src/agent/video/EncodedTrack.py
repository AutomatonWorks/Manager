"""The WebRTC video track of one stream: H.264 packets already encoded by its capture thread (CaptureLoop), which
aiortc only packetizes. Packets carry 90 kHz timestamps from the capture clock."""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Callable
from fractions import Fraction

import av
from aiortc.mediastreams import MediaStreamError, MediaStreamTrack

from automaton_manager.agent.video.CaptureLoop import CaptureLoop
from automaton_manager.agent.video.CaptureTargets import CapturePlatform
from automaton_manager.agent.video.StreamSettings import StreamSettings

CLOCK_RATE = 90_000
TIME_BASE = Fraction(1, CLOCK_RATE)
# a viewer this far behind gets the backlog dropped and resumes at the next keyframe
MAX_QUEUED_PACKETS = 30


class EncodedTrack(MediaStreamTrack):
    kind = "video"

    def __init__(self, images: tuple[str, ...], settings: StreamSettings, onGiveUp: Callable[[str], None]) -> None:
        """`onGiveUp(reason)` is called on the event loop when the capture cannot go on."""
        super().__init__()
        self._loop = asyncio.get_running_loop()
        self._queue: asyncio.Queue[av.Packet | None] = asyncio.Queue()
        self._skipToKeyframe = False
        self._started = time.monotonic()
        self._onGiveUp = onGiveUp
        self.capture = CaptureLoop(images, settings, self._FromCapture, self._GiveUpFromCapture, CapturePlatform())

    async def recv(self) -> av.Packet:
        if self.readyState != "live":
            raise MediaStreamError
        packet = await self._queue.get()
        if packet is None:
            raise MediaStreamError
        return packet

    def stop(self) -> None:
        super().stop()
        self.capture.Stop()
        self._queue.put_nowait(None)

    def RequestKeyframe(self) -> None:
        self.capture.RequestKeyframe()

    def _FromCapture(self, packet: av.Packet) -> None:
        packet.pts = round((time.monotonic() - self._started) * CLOCK_RATE)
        packet.time_base = TIME_BASE
        # the loop is gone when the agent shut down before this stream's capture thread noticed
        with contextlib.suppress(RuntimeError):
            self._loop.call_soon_threadsafe(self._Queue, packet)

    def _GiveUpFromCapture(self, reason: str) -> None:
        with contextlib.suppress(RuntimeError):
            self._loop.call_soon_threadsafe(self._onGiveUp, reason)

    def _Queue(self, packet: av.Packet) -> None:
        if self.readyState != "live":
            return
        if self._queue.qsize() >= MAX_QUEUED_PACKETS:
            while not self._queue.empty():
                self._queue.get_nowait()
            self._skipToKeyframe = True
            self.capture.RequestKeyframe()
        if self._skipToKeyframe and not packet.is_keyframe:
            return
        self._skipToKeyframe = False
        self._queue.put_nowait(packet)

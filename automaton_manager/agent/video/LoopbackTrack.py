"""The WebRTC audio track of one stream: what the PC's speakers play (windows.LoopbackCapture), turned into s16
stereo 48 kHz, the only input aiortc's Opus encoder takes, and sent in 20 ms frames on the track's own clock.
Silence fills every gap: nothing playing, a capture that has not started, a PC with no output device."""

from __future__ import annotations

import asyncio
import sys
import time
from collections.abc import Callable
from fractions import Fraction

import av
from aiortc.mediastreams import MediaStreamError, MediaStreamTrack

from automaton_manager.agent.video.PcmBuffer import FRAME_SAMPLES, SAMPLE_RATE, PcmBuffer
from automaton_manager.agent.video.PcmFormat import PcmFormat

TIME_BASE = Fraction(1, SAMPLE_RATE)

# the capture thread hands over (pcm, its format)
Sink = Callable[[bytes, PcmFormat], None]
# starts a capture feeding the sink; returns what stops it
StartCapture = Callable[[Sink], Callable[[], None]]


def LoopbackCapture() -> StartCapture | None:
    """None off Windows: the track then sends silence."""
    if sys.platform != "win32":
        return None
    # imported here: the Windows modules load ctypes.WinDLL, which the Linux agent has not
    from automaton_manager.agent.windows.LoopbackCapture import LoopbackCapture as Capture

    return lambda sink: Capture(sink).Start()


class PcmConverter:
    """Any captured format to s16 stereo 48 kHz. Called on the capture thread only."""

    def __init__(self) -> None:
        self._format: PcmFormat | None = None
        self._resampler: av.AudioResampler | None = None
        self._pts = 0

    def Convert(self, pcm: bytes, pcmFormat: PcmFormat) -> bytes:
        samples = len(pcm) // pcmFormat.blockAlign
        if samples == 0:
            return b""
        if (pcmFormat != self._format) or (self._resampler is None):
            self._format = pcmFormat
            self._resampler = av.AudioResampler(format="s16", layout="stereo", rate=SAMPLE_RATE)
            self._pts = 0
        frame = av.AudioFrame(format=pcmFormat.sampleFormat, layout=pcmFormat.layout, samples=samples, align=1)
        frame.planes[0].update(pcm[:samples * pcmFormat.blockAlign])
        frame.sample_rate = pcmFormat.rate
        frame.time_base = Fraction(1, pcmFormat.rate)
        frame.pts = self._pts
        self._pts += samples
        return b"".join(bytes(out.planes[0])[:out.samples * 4] for out in self._resampler.resample(frame))


class LoopbackTrack(MediaStreamTrack):
    kind = "audio"

    def __init__(self, startCapture: StartCapture | None) -> None:
        super().__init__()
        self._buffer = PcmBuffer()
        self._converter = PcmConverter()
        self._startCapture = startCapture
        self._stopCapture: Callable[[], None] | None = None
        self._started: float | None = None
        self._pts = 0

    async def recv(self) -> av.AudioFrame:
        if self.readyState != "live":
            raise MediaStreamError
        if self._started is None:
            # the capture starts with the first frame asked for: a viewer that offered no audio never starts it
            self._started = time.monotonic()
            if self._startCapture is not None:
                self._stopCapture = self._startCapture(self._FromCapture)
        else:
            self._pts += FRAME_SAMPLES
            wait = self._started + (self._pts / SAMPLE_RATE) - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
        frame = av.AudioFrame(format="s16", layout="stereo", samples=FRAME_SAMPLES)
        frame.planes[0].update(self._buffer.TakeFrame())
        frame.pts = self._pts
        frame.sample_rate = SAMPLE_RATE
        frame.time_base = TIME_BASE
        return frame

    def stop(self) -> None:
        super().stop()
        if self._stopCapture is not None:
            self._stopCapture()
            self._stopCapture = None

    def _FromCapture(self, pcm: bytes, pcmFormat: PcmFormat) -> None:
        self._buffer.Append(self._converter.Convert(pcm, pcmFormat))

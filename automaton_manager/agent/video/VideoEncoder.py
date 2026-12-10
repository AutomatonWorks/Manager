"""H.264 encoding of the captured frames, in this process, for WebRTC (aiortc only packetizes what comes out).

On Windows the first hardware encoder that opens wins, Media Foundation last; libx264 is never used there (no GPL
fallback). Elsewhere (the Linux e2e and dev agents, which only ever send the placeholder card) libx264 is.
Low latency: no B-frames, constant bitrate, a long GOP. Keyframes come when the viewer asks (a PLI or FIR), when the
encoder (re)starts and every KEYFRAME_SECONDS as a safety net.
"""

from __future__ import annotations

import logging
import sys
import time
from fractions import Fraction

import av
from av.video.frame import PictureType

KEYFRAME_SECONDS = 5.0
WINDOWS_ENCODERS = ("h264_nvenc", "h264_amf", "h264_qsv", "h264_mf")
OTHER_ENCODERS = ("libx264",)
# aiortc offers the constrained baseline profile; Media Foundation refuses to be asked for it and picks its own
ENCODER_OPTIONS = {
    "h264_nvenc": {"preset": "p1", "tune": "ull", "zerolatency": "1", "rc": "cbr", "forced-idr": "1",
                   "profile": "baseline", "delay": "0"},
    "h264_amf": {"usage": "ultralowlatency", "quality": "speed", "rc": "cbr", "forced_idr": "1",
                 "profile": "constrained_baseline"},
    "h264_qsv": {"preset": "veryfast", "forced_idr": "1", "look_ahead": "0", "async_depth": "1",
                 "profile": "baseline"},
    "h264_mf": {"rate_control": "cbr", "scenario": "display_remoting"},
    "libx264": {"preset": "ultrafast", "tune": "zerolatency", "forced-idr": "1", "profile": "baseline"},
}
# the encoder's own GOP, longer than the keyframe safety net so the net (by time) is what applies
GOP_FRAMES = 100_000

log = logging.getLogger("automaton_manager.agent")


class NoEncoder(Exception):
    """None of the H.264 encoders of this platform would open."""


def EncoderNames() -> tuple[str, ...]:
    return WINDOWS_ENCODERS if (sys.platform == "win32") else OTHER_ENCODERS


def _Open(name: str, width: int, height: int, fps: int, bitrate: int) -> av.VideoCodecContext:
    context = av.CodecContext.create(name, "w")
    context.width = width
    context.height = height
    context.pix_fmt = "nv12"
    context.bit_rate = bitrate
    context.framerate = Fraction(fps, 1)
    context.time_base = Fraction(1, fps)
    context.gop_size = GOP_FRAMES
    context.max_b_frames = 0
    context.options = ENCODER_OPTIONS[name]
    context.open()
    return context


class VideoEncoder:
    """Takes NV12 frames of any size; a new size restarts the encoder (its first frame is then a keyframe)."""

    def __init__(self, fps: int, bitrate: int) -> None:
        self.fps = fps
        self.bitrate = bitrate
        self.name = ""
        self._context: av.VideoCodecContext | None = None
        self._size = (0, 0)
        self._started = 0.0
        self._lastPts = -1
        self._lastKeyframe = 0.0

    def Encode(self, frame: av.VideoFrame, keyframe: bool) -> list[av.Packet]:
        if (frame.width, frame.height) != self._size:
            self._Restart(frame.width, frame.height)
        now = time.monotonic()
        # pts from the clock, so the rate control sees the real frame rate (a placeholder card comes once a second)
        self._lastPts = max(self._lastPts + 1, round((now - self._started) * self.fps))
        frame.pts = self._lastPts
        frame.time_base = self._context.time_base
        if keyframe or ((now - self._lastKeyframe) >= KEYFRAME_SECONDS):
            frame.pict_type = PictureType.I
            self._lastKeyframe = now
        else:
            frame.pict_type = PictureType.NONE
        return list(self._context.encode(frame))

    def Close(self) -> None:
        """PyAV frees a codec context (and its hardware session) when the last reference goes."""
        self._context = None
        self._size = (0, 0)

    def _Restart(self, width: int, height: int) -> None:
        self.Close()
        problems = []
        for name in EncoderNames():
            try:
                self._context = _Open(name, width, height, self.fps, self.bitrate)
            except (av.FFmpegError, ValueError) as error:
                problems.append(f"{name}: {error}")
                continue
            if name != self.name:
                log.info("video encoder: %s, %dx%d @ %d fps, %d bit/s", name, width, height, self.fps, self.bitrate)
            self.name = name
            self._size = (width, height)
            self._started = time.monotonic()
            self._lastPts = -1
            self._lastKeyframe = self._started
            return
        raise NoEncoder("no H.264 encoder would open: " + "; ".join(problems))

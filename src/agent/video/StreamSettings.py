"""What a viewer asked for in its offer (WireProtocol.VIDEO_OFFER): frame rate, width and bitrate, clamped to what the
agent sends (Ultra's MAX_STREAM_FPS and BITRATE_CEILING_RANGE)."""

from __future__ import annotations

from dataclasses import dataclass

MAX_FPS = 90
DEFAULT_FPS = 30
DEFAULT_MAX_WIDTH = 960
DEFAULT_MAX_BITRATE = 8_000_000
MIN_BITRATE = 1_000_000
MAX_BITRATE = 100_000_000


@dataclass(frozen=True)
class StreamSettings:
    fps: int
    maxWidth: int
    bitrate: int


def FromOffer(offer: dict) -> StreamSettings:
    """A missing or zero value takes the default; a value that is not a number raises ValueError."""
    fps = max(1, min(MAX_FPS, int(offer.get("fps") or DEFAULT_FPS)))
    maxWidth = max(2, int(offer.get("maxWidth") or DEFAULT_MAX_WIDTH))
    bitrate = max(MIN_BITRATE, min(MAX_BITRATE, int(offer.get("maxBitrate") or DEFAULT_MAX_BITRATE)))
    return StreamSettings(fps, maxWidth, bitrate)


def ScaledSize(width: int, height: int, maxWidth: int) -> tuple[int, int]:
    """No wider than maxWidth, same aspect, both sides even (H.264 4:2:0)."""
    outWidth = max(2, (min(width, maxWidth) // 2) * 2)
    outHeight = max(2, round((height * outWidth) / width / 2) * 2)
    return outWidth, outHeight

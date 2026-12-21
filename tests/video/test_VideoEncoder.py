"""The placeholder card and the H.264 encoder on synthetic frames (the platform's real encoder chain: a hardware one
on Windows, libx264 elsewhere). No screen is captured."""

from __future__ import annotations

import pytest

from automaton_manager.agent.video import PlaceholderCard, VideoEncoder
from automaton_manager.agent.video.VideoEncoder import NoEncoder

# Media Foundation's software encoder holds back 16 frames before its first packet
MAX_DELAY_FRAMES = 16


def _Pixel(pixels: bytes, x: int, y: int) -> tuple[int, int, int]:
    start = ((y * PlaceholderCard.WIDTH) + x) * 3
    return tuple(pixels[start:start + 3])


def test_TheCardIsDarkWithItsTextInTheMiddle():
    pixels = PlaceholderCard.CardPixels()
    assert len(pixels) == PlaceholderCard.WIDTH * PlaceholderCard.HEIGHT * 3
    assert _Pixel(pixels, 0, 0) == PlaceholderCard.BACKGROUND
    middleRow = pixels[(PlaceholderCard.HEIGHT // 2) * PlaceholderCard.WIDTH * 3:
                       ((PlaceholderCard.HEIGHT // 2) + 1) * PlaceholderCard.WIDTH * 3]
    assert bytes(PlaceholderCard.INK) in middleRow


def test_TheCardFrameIsWhatTheEncodersTake():
    frame = PlaceholderCard.CardFrame()
    assert (frame.width, frame.height, frame.format.name) == (640, 360, "nv12")


def test_TheFirstFrameAndEveryAskedOneAreKeyframes():
    encoder = VideoEncoder.VideoEncoder(30, 1_000_000)
    packets = []
    for index in range(MAX_DELAY_FRAMES + 6):
        keyframe = index == 3
        packets.extend(encoder.Encode(PlaceholderCard.CardFrame(), keyframe))
    encoder.Close()
    assert packets[0].is_keyframe
    assert sum(1 for packet in packets if packet.is_keyframe) == 2


def test_ANewSizeRestartsTheEncoderOnAKeyframe():
    encoder = VideoEncoder.VideoEncoder(30, 1_000_000)
    encoder.Encode(PlaceholderCard.CardFrame(), False)
    smaller = PlaceholderCard.CardFrame().reformat(width=320, height=180)
    packets = []
    for _ in range(MAX_DELAY_FRAMES + 1):
        packets.extend(encoder.Encode(smaller.reformat(), False))
    encoder.Close()
    assert packets[0].is_keyframe


def test_WithNoEncoderThatOpensTheStreamCannotStart(monkeypatch):
    monkeypatch.setattr(VideoEncoder, "EncoderNames", lambda: ("no_such_encoder",))
    with pytest.raises(NoEncoder):
        VideoEncoder.VideoEncoder(30, 1_000_000).Encode(PlaceholderCard.CardFrame(), False)


def test_LibX264IsNeverAWindowsEncoder(monkeypatch):
    monkeypatch.setattr(VideoEncoder.sys, "platform", "win32")
    assert "libx264" not in VideoEncoder.EncoderNames()
    assert VideoEncoder.EncoderNames()[-1] == "h264_mf"

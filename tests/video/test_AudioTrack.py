"""The stream's sound: the speakers' format (PcmFormat), the backlog (PcmBuffer), the conversion to what the Opus
encoder takes and the paced track (LoopbackTrack), fed by a fake capture instead of the PC's speakers."""

from __future__ import annotations

import asyncio
import struct

import pytest

from automaton_manager.agent.video.PcmBuffer import FRAME_BYTES, MAX_BYTES, PcmBuffer
from automaton_manager.agent.video.PcmFormat import FromWaveFormat, PcmFormat, UnsupportedFormat

FLOAT_STEREO_48K = PcmFormat(48_000, 2, "flt")


def test_TheSpeakersFormatIsReadFromTheWaveFormat():
    assert FromWaveFormat(0xFFFE, 2, 48_000, 32, 3) == FLOAT_STEREO_48K
    assert FromWaveFormat(3, 2, 44_100, 32, 0) == PcmFormat(44_100, 2, "flt")
    assert FromWaveFormat(0xFFFE, 6, 48_000, 16, 1) == PcmFormat(48_000, 6, "s16")
    assert FromWaveFormat(1, 2, 48_000, 32, 0).blockAlign == 8
    assert PcmFormat(48_000, 2, "s16").blockAlign == 4


def test_A24BitOrOddChannelFormatIsNotSupported():
    with pytest.raises(UnsupportedFormat):
        FromWaveFormat(0xFFFE, 2, 48_000, 24, 1)
    with pytest.raises(UnsupportedFormat):
        FromWaveFormat(3, 12, 48_000, 32, 0)


def test_AShortBacklogIsPaddedWithSilence():
    buffer = PcmBuffer()
    buffer.Append(b"\x01\x02\x03\x04" * 10)
    frame = buffer.TakeFrame()
    assert len(frame) == FRAME_BYTES
    assert frame[:40] == b"\x01\x02\x03\x04" * 10
    assert frame[40:] == bytes(FRAME_BYTES - 40)
    assert buffer.TakeFrame() == bytes(FRAME_BYTES)


def test_ALongBacklogDropsItsOldest():
    buffer = PcmBuffer()
    buffer.Append(b"\xaa" * 8 + b"\x01\x02\x03\x04" * (MAX_BYTES // 4))
    assert buffer.Size() == MAX_BYTES
    assert buffer.TakeFrame()[:4] == b"\x01\x02\x03\x04"


def _FloatStereo(samples: int, value: float) -> bytes:
    return struct.pack(f"<{samples * 2}f", *([value] * (samples * 2)))


def test_CapturedFloatSoundBecomesS16Stereo48k():
    loopback = pytest.importorskip("automaton_manager.agent.video.LoopbackTrack")
    converter = loopback.PcmConverter()
    pcm = b"".join(converter.Convert(_FloatStereo(480, 0.5), FLOAT_STEREO_48K) for _ in range(10))
    values = struct.unpack(f"<{len(pcm) // 2}h", pcm)
    assert len(values) > 0
    assert all(abs(value - 16384) <= 2 for value in values[len(values) // 2:])


def test_TheTrackStartsItsCaptureAtTheFirstFrameAndStopsItWithTheStream():
    loopback = pytest.importorskip("automaton_manager.agent.video.LoopbackTrack")
    started, stopped = [], []

    def StartCapture(sink):
        started.append(sink)
        return lambda: stopped.append(True)

    async def Scenario():
        track = loopback.LoopbackTrack(StartCapture)
        assert not started
        first = await track.recv()
        started[0](_FloatStereo(960, 0.25), FLOAT_STEREO_48K)
        frames = [await track.recv() for _ in range(3)]
        track.stop()
        return first, frames

    first, frames = asyncio.run(Scenario())
    assert len(started) == 1
    assert stopped == [True]
    assert (first.format.name, first.layout.name, first.samples, first.sample_rate) == ("s16", "stereo", 960, 48_000)
    assert [frame.pts for frame in frames] == [960, 1920, 2880]
    heard = b"".join(bytes(frame.planes[0]) for frame in frames)
    assert any(heard)


def test_ATrackWithNoCaptureSendsSilence():
    loopback = pytest.importorskip("automaton_manager.agent.video.LoopbackTrack")

    async def Scenario():
        track = loopback.LoopbackTrack(None)
        frame = await track.recv()
        track.stop()
        return frame

    assert not any(bytes(asyncio.run(Scenario()).planes[0]))

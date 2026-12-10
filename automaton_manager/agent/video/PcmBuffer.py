"""The audio track's backlog: s16 stereo 48 kHz bytes from the capture thread, taken by the sender one 20 ms frame
at a time. Short of a frame, the rest is silence; past MAX_MS the oldest is dropped, so the sound never trails the
picture by more than that."""

from __future__ import annotations

import math
import threading

SAMPLE_RATE = 48_000
CHANNELS = 2
SAMPLE_BYTES = 2
BLOCK = CHANNELS * SAMPLE_BYTES
FRAME_SAMPLES = 960
FRAME_BYTES = FRAME_SAMPLES * BLOCK
MAX_MS = 200
MAX_BYTES = (SAMPLE_RATE * MAX_MS // 1000) * BLOCK


class PcmBuffer:
    def __init__(self) -> None:
        self._data = bytearray()
        # the capture thread appends, the event loop takes
        self._lock = threading.Lock()

    def Append(self, pcm: bytes) -> None:
        with self._lock:
            self._data += pcm
            excess = len(self._data) - MAX_BYTES
            if excess > 0:
                # whole sample frames only, or every sample after would be read shifted
                dropped = math.ceil(excess / BLOCK) * BLOCK
                del self._data[:dropped]

    def TakeFrame(self) -> bytes:
        with self._lock:
            frame = bytes(self._data[:FRAME_BYTES])
            del self._data[:FRAME_BYTES]
        return frame + bytes(FRAME_BYTES - len(frame))

    def Size(self) -> int:
        with self._lock:
            return len(self._data)

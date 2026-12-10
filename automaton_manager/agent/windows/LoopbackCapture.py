"""What this PC's speakers play, read through WASAPI loopback on the default output device: everything the PC plays,
the game and every other app. One capture thread per stream; it follows the default output when it changes and
starts over when the device goes away.

  IAudioClient         3 Initialize, 8 GetMixFormat, 10 Start, 11 Stop, 14 GetService
  IAudioCaptureClient  3 GetBuffer, 4 ReleaseBuffer, 5 GetNextPacketSize
  IMMDevice            5 GetId
"""

from __future__ import annotations

import contextlib
import ctypes
import logging
import threading
import time
from collections.abc import Callable

from automaton_manager.agent.video.PcmFormat import FromWaveFormat, PcmFormat, UnsupportedFormat
from automaton_manager.agent.windows import CoreAudio

IID_AUDIO_CLIENT = "{1CB9AD4C-DBFA-4C32-B178-C2F568A703B2}"
IID_AUDIO_CAPTURE_CLIENT = "{C8ADBD64-E71E-48A0-A4DE-185C395CD317}"
SHAREMODE_SHARED = 0
STREAMFLAGS_LOOPBACK = 0x00020000
BUFFERFLAGS_SILENT = 0x2
# 100 ns units: the shared buffer holds this much while the thread sleeps between polls
BUFFER_HNS = 2_000_000
POLL_SECONDS = 0.01
# how often the default output is checked for a change (headphones plugged in)
DEVICE_CHECK_SECONDS = 2.0
RETRY_SECONDS = 2.0

log = logging.getLogger("automaton_manager.agent")


class _WaveFormat(ctypes.Structure):
    _fields_ = [("tag", ctypes.c_ushort), ("channels", ctypes.c_ushort), ("rate", ctypes.c_uint),
                ("bytesPerSecond", ctypes.c_uint), ("blockAlign", ctypes.c_ushort), ("bits", ctypes.c_ushort),
                ("extraSize", ctypes.c_ushort)]


# WAVEFORMATEXTENSIBLE's SubFormat GUID starts 24 bytes in; its first two bytes hold the plain format tag
SUBFORMAT_OFFSET = 24


def _ReadFormat(ptr: int) -> PcmFormat:
    wave = _WaveFormat.from_address(ptr)
    subTag = ctypes.c_ushort.from_address(ptr + SUBFORMAT_OFFSET).value if (wave.extraSize >= 22) else 0
    return FromWaveFormat(wave.tag, wave.channels, wave.rate, wave.bits, subTag)


def _DeviceId(device: int) -> str:
    text = ctypes.c_void_p()
    CoreAudio.ComCall(device, 5, (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(text)))
    try:
        return ctypes.wstring_at(text.value)
    finally:
        CoreAudio.FreeTaskMemory(text.value)


def _DefaultDeviceId(enumerator: int) -> str:
    device = CoreAudio.DefaultRenderDevice(enumerator)
    try:
        return _DeviceId(device)
    finally:
        CoreAudio.Release(device)


class LoopbackCapture:
    def __init__(self, sink: Callable[[bytes, PcmFormat], None]) -> None:
        self._sink = sink
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._Run, name="audio-loopback", daemon=True)
        self._failing = ""

    def Start(self) -> Callable[[], None]:
        self._thread.start()
        return self.Stop

    def Stop(self) -> None:
        self._stop.set()

    def _Run(self) -> None:
        CoreAudio.InitThread()
        while not self._stop.is_set():
            try:
                self._CaptureDevice()
            except UnsupportedFormat as error:
                log.warning("audio capture stopped: %s", error)
                return
            except OSError as error:
                # no output device, or it went away: said once until it works again
                if str(error) != self._failing:
                    log.warning("audio capture: %s", error)
                    self._failing = str(error)
                self._stop.wait(RETRY_SECONDS)

    def _CaptureDevice(self) -> None:
        enumerator = CoreAudio.DeviceEnumerator()
        device = client = capture = 0
        mixFormat = ctypes.c_void_p()
        try:
            device = CoreAudio.DefaultRenderDevice(enumerator)
            deviceId = _DeviceId(device)
            client = CoreAudio.Activate(device, IID_AUDIO_CLIENT)
            CoreAudio.ComCall(client, 8, (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(mixFormat)))
            pcmFormat = _ReadFormat(mixFormat.value)
            CoreAudio.ComCall(client, 3, (ctypes.c_int, SHAREMODE_SHARED), (ctypes.c_uint, STREAMFLAGS_LOOPBACK),
                              (ctypes.c_longlong, BUFFER_HNS), (ctypes.c_longlong, 0), (ctypes.c_void_p, mixFormat.value),
                              (ctypes.c_void_p, None))
            capture = self._Service(client)
            CoreAudio.ComCall(client, 10)
            if self._failing:
                log.info("audio capture works again")
                self._failing = ""
            try:
                self._Pump(capture, pcmFormat, enumerator, deviceId)
            finally:
                with contextlib.suppress(OSError):
                    CoreAudio.ComCall(client, 11)
        finally:
            CoreAudio.Release(capture)
            CoreAudio.Release(client)
            CoreAudio.Release(device)
            CoreAudio.Release(enumerator)
            CoreAudio.FreeTaskMemory(mixFormat.value)

    @staticmethod
    def _Service(client: int) -> int:
        capture = ctypes.c_void_p()
        iid = CoreAudio.Guid(IID_AUDIO_CAPTURE_CLIENT)
        CoreAudio.ComCall(client, 14, (ctypes.c_void_p, ctypes.addressof(iid)),
                          (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(capture)))
        return capture.value or 0

    def _Pump(self, capture: int, pcmFormat: PcmFormat, enumerator: int, deviceId: str) -> None:
        """Until Stop, or until the default output is another device (the caller then starts over on it)."""
        checked = time.monotonic()
        while not self._stop.wait(POLL_SECONDS):
            self._Drain(capture, pcmFormat)
            if (time.monotonic() - checked) >= DEVICE_CHECK_SECONDS:
                checked = time.monotonic()
                if _DefaultDeviceId(enumerator) != deviceId:
                    return

    def _Drain(self, capture: int, pcmFormat: PcmFormat) -> None:
        while True:
            pending = ctypes.c_uint(0)
            CoreAudio.ComCall(capture, 5, (ctypes.POINTER(ctypes.c_uint), ctypes.byref(pending)))
            if pending.value == 0:
                return
            data = ctypes.c_void_p()
            frames = ctypes.c_uint(0)
            flags = ctypes.c_uint(0)
            CoreAudio.ComCall(capture, 3, (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(data)),
                              (ctypes.POINTER(ctypes.c_uint), ctypes.byref(frames)),
                              (ctypes.POINTER(ctypes.c_uint), ctypes.byref(flags)), (ctypes.c_void_p, None),
                              (ctypes.c_void_p, None))
            size = frames.value * pcmFormat.blockAlign
            pcm = bytes(size) if (flags.value & BUFFERFLAGS_SILENT) else ctypes.string_at(data.value, size)
            CoreAudio.ComCall(capture, 4, (ctypes.c_uint, frames.value))
            self._sink(pcm, pcmFormat)

"""The game's mute in the Windows volume mixer, the same switch as commons' MuteGameHK (utils/audio/GameAudio): every audio
session the game's processes own, on every active output device, muted or unmuted together. The status bar's
speaker reads the mixer, so it follows a mute made from here.

  IAudioSessionManager2   5 GetSessionEnumerator
  IAudioSessionEnumerator 3 GetCount, 4 GetSession
  IAudioSessionControl    3 GetState
  IAudioSessionControl2   14 GetProcessId
  ISimpleAudioVolume      5 SetMute, 6 GetMute
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from automaton_manager.agent.windows import CoreAudio

IID_SESSION_MANAGER2 = "{77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F}"
IID_SESSION_CONTROL2 = "{BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D}"
IID_SIMPLE_VOLUME = "{87CE5498-68D6-44E5-9215-6DA47EF883D8}"
SESSION_STATE_EXPIRED = 2


def _SessionPid(control: int) -> int:
    control2 = CoreAudio.Query(control, IID_SESSION_CONTROL2)
    try:
        pid = wintypes.DWORD(0)
        CoreAudio.ComCall(control2, 14, (ctypes.POINTER(wintypes.DWORD), ctypes.byref(pid)))
        return pid.value
    finally:
        CoreAudio.Release(control2)


def _DeviceVolumes(device: int, pids: set[int], volumes: list[int]) -> None:
    manager = CoreAudio.Activate(device, IID_SESSION_MANAGER2)
    sessions = ctypes.c_void_p()
    try:
        CoreAudio.ComCall(manager, 5, (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(sessions)))
        count = ctypes.c_int(0)
        CoreAudio.ComCall(sessions.value, 3, (ctypes.POINTER(ctypes.c_int), ctypes.byref(count)))
        for index in range(count.value):
            control = ctypes.c_void_p()
            CoreAudio.ComCall(sessions.value, 4, (ctypes.c_int, index), (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(control)))
            try:
                state = ctypes.c_int(0)
                CoreAudio.ComCall(control.value, 3, (ctypes.POINTER(ctypes.c_int), ctypes.byref(state)))
                if (state.value != SESSION_STATE_EXPIRED) and (_SessionPid(control.value) in pids):
                    volumes.append(CoreAudio.Query(control.value, IID_SIMPLE_VOLUME))
            finally:
                CoreAudio.Release(control.value)
    finally:
        CoreAudio.Release(sessions.value)
        CoreAudio.Release(manager)


def _GameVolumes(pids: set[int]) -> list[int]:
    """ISimpleAudioVolume of every live session of these processes; the caller releases each."""
    CoreAudio.InitThread()
    enumerator = CoreAudio.DeviceEnumerator()
    volumes: list[int] = []
    try:
        for device in CoreAudio.ActiveRenderDevices(enumerator):
            try:
                _DeviceVolumes(device, pids, volumes)
            finally:
                CoreAudio.Release(device)
    finally:
        CoreAudio.Release(enumerator)
    return volumes


def _AllMuted(volumes: list[int]) -> bool:
    for volume in volumes:
        muted = ctypes.c_int(0)
        CoreAudio.ComCall(volume, 6, (ctypes.POINTER(ctypes.c_int), ctypes.byref(muted)))
        if not muted.value:
            return False
    return True


def GameMuted(pids: set[int]) -> bool | None:
    """None while the game has no entry in the mixer (it has played no sound yet)."""
    volumes = _GameVolumes(pids)
    try:
        return None if (len(volumes) == 0) else _AllMuted(volumes)
    finally:
        for volume in volumes:
            CoreAudio.Release(volume)


def SetGameMuted(pids: set[int], mute: bool) -> bool | None:
    """The state afterwards; None, and nothing done, while the game has no entry in the mixer."""
    volumes = _GameVolumes(pids)
    try:
        if len(volumes) == 0:
            return None
        for volume in volumes:
            CoreAudio.ComCall(volume, 5, (ctypes.c_int, int(mute)), (ctypes.c_void_p, None))
        return mute
    finally:
        for volume in volumes:
            CoreAudio.Release(volume)

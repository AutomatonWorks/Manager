"""The Core Audio COM plumbing shared by GameAudio (the volume mixer's per-app mute) and LoopbackCapture (what the
speakers play), called through raw vtables with ctypes, as commons' utils/audio/GameAudio does: no COM library needed.

Interfaces and the vtable slots used (0-2 are IUnknown's QueryInterface, AddRef, Release):
  IMMDeviceEnumerator  3 EnumAudioEndpoints, 4 GetDefaultAudioEndpoint
  IMMDeviceCollection  3 GetCount, 4 Item
  IMMDevice            3 Activate
"""

from __future__ import annotations

import ctypes
import uuid

HRESULT = ctypes.c_long

CLSID_DEVICE_ENUMERATOR = "{BCDE0395-E52F-467C-8E3D-C4579291692E}"
IID_DEVICE_ENUMERATOR = "{A95664D2-9614-4F35-A746-DE8DB63617E6}"
CLSCTX_ALL = 0x17
COINIT_MULTITHREADED = 0
E_RENDER = 0
E_CONSOLE = 0
DEVICE_STATE_ACTIVE = 1

_ole32 = ctypes.WinDLL("ole32")
_ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, ctypes.c_uint]
_ole32.CoInitializeEx.restype = HRESULT
_ole32.CoCreateInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
_ole32.CoCreateInstance.restype = HRESULT
_ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]


def Guid(text: str) -> ctypes.Array:
    return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


def ComCall(ptr: int, index: int, *args: tuple) -> int:
    """Calls slot `index` of the interface at `ptr`; args are (ctype, value) pairs. A failed HRESULT raises OSError;
    a success code (S_FALSE, AUDCLNT_S_BUFFER_EMPTY) is returned."""
    vtable = ctypes.cast(ctypes.c_void_p(ptr), ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    prototype = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, *(argType for argType, _ in args))
    result = prototype(vtable[index])(ptr, *(value for _, value in args))
    if result < 0:
        raise OSError(result, f"COM call {index} failed: 0x{result & 0xFFFFFFFF:08X}")
    return result


def Release(ptr: int | None) -> None:
    if ptr:
        vtable = ctypes.cast(ctypes.c_void_p(ptr), ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])(ptr)


def Query(ptr: int, iid: str) -> int:
    out = ctypes.c_void_p()
    iidBuffer = Guid(iid)
    ComCall(ptr, 0, (ctypes.c_void_p, ctypes.addressof(iidBuffer)), (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(out)))
    return out.value or 0


def InitThread() -> None:
    """Once per thread before any other call here; a thread already initialised (another model included) is fine."""
    _ole32.CoInitializeEx(None, COINIT_MULTITHREADED)


def FreeTaskMemory(ptr: int | None) -> None:
    if ptr:
        _ole32.CoTaskMemFree(ptr)


def DeviceEnumerator() -> int:
    enumerator = ctypes.c_void_p()
    result = _ole32.CoCreateInstance(ctypes.byref(Guid(CLSID_DEVICE_ENUMERATOR)), None, CLSCTX_ALL,
                                     ctypes.byref(Guid(IID_DEVICE_ENUMERATOR)), ctypes.byref(enumerator))
    if result < 0:
        raise OSError(result, f"CoCreateInstance failed: 0x{result & 0xFFFFFFFF:08X}")
    return enumerator.value or 0


def Activate(device: int, iid: str) -> int:
    """The `iid` interface of an IMMDevice (IAudioClient, IAudioSessionManager2)."""
    out = ctypes.c_void_p()
    iidBuffer = Guid(iid)
    ComCall(device, 3, (ctypes.c_void_p, ctypes.addressof(iidBuffer)), (ctypes.c_uint, CLSCTX_ALL),
            (ctypes.c_void_p, None), (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(out)))
    return out.value or 0


def ActiveRenderDevices(enumerator: int) -> list[int]:
    """Every active output device; the caller releases each."""
    collection = ctypes.c_void_p()
    ComCall(enumerator, 3, (ctypes.c_int, E_RENDER), (ctypes.c_uint, DEVICE_STATE_ACTIVE),
            (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(collection)))
    try:
        count = ctypes.c_uint(0)
        ComCall(collection.value, 3, (ctypes.POINTER(ctypes.c_uint), ctypes.byref(count)))
        devices = []
        for index in range(count.value):
            device = ctypes.c_void_p()
            ComCall(collection.value, 4, (ctypes.c_uint, index), (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(device)))
            devices.append(device.value or 0)
        return devices
    finally:
        Release(collection.value)


def DefaultRenderDevice(enumerator: int) -> int:
    """The output Windows plays to now; the caller releases it."""
    device = ctypes.c_void_p()
    ComCall(enumerator, 4, (ctypes.c_int, E_RENDER), (ctypes.c_int, E_CONSOLE),
            (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(device)))
    return device.value or 0

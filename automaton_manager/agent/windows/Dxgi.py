"""The monitors of the first graphics adapter, in DXGI's order (Ultra's windows/dxgi.py): ddagrab picks a monitor by
its index in this list, which needn't match the order Windows numbers them in."""

from __future__ import annotations

import ctypes
from ctypes import wintypes


class _Guid(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class _OutputDesc(ctypes.Structure):  # DXGI_OUTPUT_DESC
    _fields_ = [("DeviceName", wintypes.WCHAR * 32), ("DesktopCoordinates", wintypes.RECT),
                ("AttachedToDesktop", wintypes.BOOL), ("Rotation", ctypes.c_uint),
                ("Monitor", wintypes.HMONITOR)]


IID_IDXGI_FACTORY1 = _Guid(0x770AAE78, 0xF26F, 0x4DBA,
                           (ctypes.c_ubyte * 8)(0xA8, 0x29, 0x25, 0x3C, 0x83, 0xD1, 0xB3, 0x87))

# COM vtable slots
_RELEASE = 2
_FACTORY_ENUM_ADAPTERS = 7
_ADAPTER_ENUM_OUTPUTS = 7
_OUTPUT_GET_DESC = 7


def _Method(target: ctypes.c_void_p, slot: int, *argtypes):
    vtable = ctypes.cast(target, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vtable[slot])


def _Release(target: ctypes.c_void_p) -> None:
    vtable = ctypes.cast(target, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[_RELEASE])(target)


def _OutputRect(output: ctypes.c_void_p) -> tuple[int, int, int, int] | None:
    desc = _OutputDesc()
    if _Method(output, _OUTPUT_GET_DESC, ctypes.POINTER(_OutputDesc))(output, ctypes.byref(desc)) < 0:
        return None
    rect = desc.DesktopCoordinates
    return rect.left, rect.top, rect.right, rect.bottom


def _AdapterOutputs(adapter: ctypes.c_void_p) -> list[tuple[int, int, int, int]]:
    rects = []
    enumOutputs = _Method(adapter, _ADAPTER_ENUM_OUTPUTS, ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p))
    index = 0
    while True:
        output = ctypes.c_void_p()
        if enumOutputs(adapter, index, ctypes.byref(output)) < 0:
            break  # DXGI_ERROR_NOT_FOUND past the last one
        try:
            rect = _OutputRect(output)
            if rect is not None:
                rects.append(rect)
        finally:
            _Release(output)
        index += 1
    return rects


def Outputs() -> list[tuple[int, int, int, int]]:
    """(left, top, right, bottom) desktop rectangle of each monitor on adapter 0, the adapter ddagrab captures from.
    Empty if DXGI isn't available."""
    factory = ctypes.c_void_p()
    if ctypes.windll.dxgi.CreateDXGIFactory1(ctypes.byref(IID_IDXGI_FACTORY1), ctypes.byref(factory)) < 0:
        return []
    try:
        adapter = ctypes.c_void_p()
        enumAdapters = _Method(factory, _FACTORY_ENUM_ADAPTERS, ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p))
        if enumAdapters(factory, 0, ctypes.byref(adapter)) < 0:
            return []
        try:
            return _AdapterOutputs(adapter)
        finally:
            _Release(adapter)
    finally:
        _Release(factory)

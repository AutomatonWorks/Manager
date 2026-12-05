"""Finding files by name through a drive's NTFS index, the way "Everything" does: FSCTL_ENUM_USN_DATA on the volume
lists every MFT record (file id, name, attributes) in a few large reads, without touching a folder. Only the
records named like the exe are turned into paths, each by OpenFileById + GetFinalPathNameByHandleW: a search
matches a handful of records, so asking the file system for those few paths beats keeping the parent of every one of
a drive's millions of records in memory to rebuild them, and gives the path as it is now.

Needs an elevated process (the volume handle) and an NTFS drive; anything else raises OSError and ExeSearch walks
the drive instead."""

from __future__ import annotations

import ctypes
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

from automaton_manager.desktop.windows import UsnRecords

FSCTL_ENUM_USN_DATA = 0x000900B3
GENERIC_READ = 0x80000000
FILE_READ_ATTRIBUTES = 0x80
FILE_SHARE_ALL = 0x7
OPEN_EXISTING = 3
FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
ERROR_HANDLE_EOF = 38
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
FILE_ID_TYPE = 0
EXTENDED_FILE_ID_TYPE = 2
SHORT_FILE_ID_BYTES = 8
FILE_ID_BYTES = 16
MAX_USN = 0x7FFFFFFFFFFFFFFF
READ_BYTES = 1 << 20
MAX_PATH_CHARS = 32768
FILE_SYSTEM_NAME_CHARS = 64
NTFS = "NTFS"
LONG_PATH_PREFIX = "\\\\?\\"


class _MftEnumData(ctypes.Structure):
    # MFT_ENUM_DATA_V0: answered with V2 records
    _fields_ = [("StartFileReferenceNumber", ctypes.c_uint64), ("LowUsn", ctypes.c_int64),
                ("HighUsn", ctypes.c_int64)]


class _FileIdDescriptor(ctypes.Structure):
    # the union (LARGE_INTEGER FileId / FILE_ID_128 ExtendedFileId) as its 16 bytes
    _fields_ = [("dwSize", wintypes.DWORD), ("Type", ctypes.c_int), ("FileId", ctypes.c_ubyte * FILE_ID_BYTES)]


_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                  wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
_kernel32.CreateFileW.restype = wintypes.HANDLE
_kernel32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                      ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
_kernel32.DeviceIoControl.restype = wintypes.BOOL
_kernel32.OpenFileById.argtypes = [wintypes.HANDLE, ctypes.POINTER(_FileIdDescriptor), wintypes.DWORD,
                                   wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
_kernel32.OpenFileById.restype = wintypes.HANDLE
_kernel32.GetFinalPathNameByHandleW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
_kernel32.GetFinalPathNameByHandleW.restype = wintypes.DWORD
_kernel32.GetVolumeInformationW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD,
                                            ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
                                            ctypes.POINTER(wintypes.DWORD), wintypes.LPWSTR, wintypes.DWORD]
_kernel32.GetVolumeInformationW.restype = wintypes.BOOL
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL


def _Open(path: str, access: int) -> int:
    handle = _kernel32.CreateFileW(path, access, FILE_SHARE_ALL, None, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS,
                                   None)
    if handle in (None, INVALID_HANDLE_VALUE):
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def _RequireNtfs(root: Path) -> None:
    fileSystem = ctypes.create_unicode_buffer(FILE_SYSTEM_NAME_CHARS)
    if not _kernel32.GetVolumeInformationW(str(root), None, 0, None, None, None, fileSystem, FILE_SYSTEM_NAME_CHARS):
        raise ctypes.WinError(ctypes.get_last_error())
    if fileSystem.value != NTFS:
        raise OSError(f"{root} is {fileSystem.value or 'unformatted'}, not {NTFS}")


def _MatchingIds(volume: int, fileName: str, cancelled: Callable[[], bool]) -> list[bytes]:
    request = _MftEnumData(0, 0, MAX_USN)
    buffer = ctypes.create_string_buffer(READ_BYTES)
    returned = wintypes.DWORD()
    ids: list[bytes] = []
    while not cancelled():
        if not _kernel32.DeviceIoControl(volume, FSCTL_ENUM_USN_DATA, ctypes.byref(request), ctypes.sizeof(request),
                                         buffer, READ_BYTES, ctypes.byref(returned), None):
            error = ctypes.get_last_error()
            if error == ERROR_HANDLE_EOF:
                break
            raise ctypes.WinError(error)
        output = ctypes.string_at(buffer, returned.value)
        ids += UsnRecords.MatchingFileIds(output, fileName)
        request.StartFileReferenceNumber = UsnRecords.NextStart(output)
    return ids


def _Descriptor(fileId: bytes) -> _FileIdDescriptor:
    idType = FILE_ID_TYPE if (len(fileId) == SHORT_FILE_ID_BYTES) else EXTENDED_FILE_ID_TYPE
    padded = (ctypes.c_ubyte * FILE_ID_BYTES).from_buffer_copy(fileId.ljust(FILE_ID_BYTES, b"\0"))
    return _FileIdDescriptor(ctypes.sizeof(_FileIdDescriptor), idType, padded)


def _PathOf(hint: int, fileId: bytes) -> Path | None:
    """None when the file is gone or can't be opened."""
    descriptor = _Descriptor(fileId)
    handle = _kernel32.OpenFileById(hint, ctypes.byref(descriptor), FILE_READ_ATTRIBUTES, FILE_SHARE_ALL, None, 0)
    if handle in (None, INVALID_HANDLE_VALUE):
        return None
    try:
        text = ctypes.create_unicode_buffer(MAX_PATH_CHARS)
        length = _kernel32.GetFinalPathNameByHandleW(handle, text, MAX_PATH_CHARS, 0)
    finally:
        _kernel32.CloseHandle(handle)
    if (length == 0) or (length >= MAX_PATH_CHARS):
        return None
    return Path(text.value.removeprefix(LONG_PATH_PREFIX))


def Find(root: Path, fileName: str, cancelled: Callable[[], bool]) -> list[Path]:
    """The files named `fileName` (any case) on the drive of `root`, stopping once `cancelled` says so."""
    _RequireNtfs(root)
    volume = _Open(f"\\\\.\\{root.drive}", GENERIC_READ)
    try:
        ids = _MatchingIds(volume, fileName, cancelled)
    finally:
        _kernel32.CloseHandle(volume)
    hint = _Open(str(root), FILE_READ_ATTRIBUTES)
    try:
        paths = [_PathOf(hint, fileId) for fileId in ids]
    finally:
        _kernel32.CloseHandle(hint)
    return [path for path in paths if path is not None]

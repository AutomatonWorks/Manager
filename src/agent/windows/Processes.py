"""Process lookups and kills for the run engine and the game presence (Ultra's psutil calls in windows/winutil.py).

One Toolhelp32 snapshot lists every process with its parent and exe name without opening any of them, so a
process the agent may not open (an anti-cheat protected game) is still seen. Killing is TerminateProcess, which is
what psutil's terminate() and kill() both do on Windows.
"""

from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

import pywintypes
import win32api
import win32con
import win32event
import win32process

TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
ERROR_INVALID_PARAMETER = 87
# how long a hard-killed process gets to actually go away
KILL_SETTLE_SECONDS = 2.0
KILL_TIMEOUT_SECONDS = 5.0


class _ProcessEntry(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260)]


_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
_kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
_kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry)]
_kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry)]
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


def Snapshot() -> list[tuple[int, int, str]]:
    """(pid, parent pid, exe name) of every process."""
    handle = _kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if handle == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    found = []
    try:
        entry = _ProcessEntry(dwSize=ctypes.sizeof(_ProcessEntry))
        more = _kernel32.Process32FirstW(handle, ctypes.byref(entry))
        while more:
            found.append((entry.th32ProcessID, entry.th32ParentProcessID, entry.szExeFile))
            more = _kernel32.Process32NextW(handle, ctypes.byref(entry))
    finally:
        _kernel32.CloseHandle(handle)
    return found


def NamesByPid() -> dict[int, str]:
    return {pid: name for pid, _parent, name in Snapshot()}


def PidsByName(imageName: str) -> set[int]:
    target = imageName.casefold()
    return {pid for pid, _parent, name in Snapshot() if name.casefold() == target}


def AnyProcessByName(imageName: str) -> bool:
    return bool(PidsByName(imageName))


def RunningImageNames(imageNames) -> set[str]:
    """Casefolded subset of `imageNames` with at least one live process; one scan however many are asked about.

    A process existing is NOT the game being open: HoYoverse titles leave an anti-cheat or crash handler process
    behind under the same exe name after the game window closed. GameWindows.ImagesWithWindow says "open"."""
    targets = {name.casefold() for name in imageNames if name}
    if not targets:
        return set()
    return {name.casefold() for _pid, _parent, name in Snapshot() if name.casefold() in targets}


def ExePathsByName(imageName: str) -> list[str]:
    """The full exe path of every live process named `imageName`; one this process may not open is left out."""
    paths = []
    for pid in sorted(PidsByName(imageName)):
        try:
            handle = win32api.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        except pywintypes.error:
            continue
        try:
            paths.append(win32process.GetModuleFileNameEx(handle, None))
        except pywintypes.error:
            continue
        finally:
            win32api.CloseHandle(handle)
    return paths


def IsAlive(pid: int) -> bool:
    try:
        handle = win32api.OpenProcess(win32con.SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    except pywintypes.error as error:
        # a pid that does not exist; any other refusal (access denied) means there is a process to refuse
        return error.winerror != ERROR_INVALID_PARAMETER
    try:
        return win32event.WaitForSingleObject(handle, 0) == win32event.WAIT_TIMEOUT
    finally:
        win32api.CloseHandle(handle)


def _Terminate(pid: int) -> None:
    try:
        handle = win32api.OpenProcess(win32con.PROCESS_TERMINATE, False, pid)
    except pywintypes.error:
        return
    try:
        win32process.TerminateProcess(handle, 1)
    except pywintypes.error:
        # HoYoverse's anti-cheat driver (mhyprot2) can block TerminateProcess even from an elevated caller
        pass
    finally:
        win32api.CloseHandle(handle)


def _WaitGone(pids: list[int], seconds: float) -> list[int]:
    """The pids still alive after waiting up to `seconds` for them."""
    deadline = time.monotonic() + seconds
    alive = [pid for pid in pids if IsAlive(pid)]
    while alive and (time.monotonic() < deadline):
        time.sleep(0.1)
        alive = [pid for pid in alive if IsAlive(pid)]
    return alive


def _Descendants(pid: int) -> list[int]:
    children: dict[int, list[int]] = {}
    for child, parent, _name in Snapshot():
        children.setdefault(parent, []).append(child)
    found, pending = [], [pid]
    while pending:
        for child in children.get(pending.pop(), []):
            if (child not in found) and (child != pid):
                found.append(child)
                pending.append(child)
    return found


def KillProcessTree(pid: int, timeout: float = KILL_TIMEOUT_SECONDS) -> bool:
    """Kills a process and everything under it. False when any of them outlived the kill (an anti-cheat protected
    game denies it)."""
    if not IsAlive(pid):
        return True
    victims = [*_Descendants(pid), pid]
    for victim in victims:
        _Terminate(victim)
    return not _WaitGone(victims, timeout + KILL_SETTLE_SECONDS)


def KillProcessesByName(imageName: str, timeout: float = KILL_TIMEOUT_SECONDS) -> int:
    """Kills every process with this exe name; how many there were."""
    victims = sorted(PidsByName(imageName))
    for victim in victims:
        _Terminate(victim)
    _WaitGone(victims, timeout)
    return len(victims)

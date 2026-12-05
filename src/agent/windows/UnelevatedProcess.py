"""Runs a process as the logged-on user's normal (unelevated) self, even from the elevated agent.

The agent runs elevated so the automatons it starts for a run inherit admin without a UAC prompt (the game is
elevated, and only an elevated automaton may send it input). The settings CLI and the manifest export never touch
the game, so they must not get admin: they run with the token of the shell (explorer.exe), which is the user's
unelevated token. CreateProcessWithTokenW takes that token with the SeImpersonatePrivilege every elevated admin
holds; CreateProcessAsUser would need SeAssignPrimaryTokenPrivilege, which admins lack. pywin32 has no wrapper for
CreateProcessWithTokenW and GetShellWindow, hence ctypes. When the agent is not elevated, a plain child is already
unelevated.

The automatons' exes ask for admin in their Windows manifest, so an unelevated start fails with error 740 unless
the child's environment carries __COMPAT_LAYER=RunAsInvoker, which tells Windows to run it at the caller's level.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
from ctypes import wintypes

import win32api
import win32con
import win32event
import win32process
import win32security

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
CREATE_UNICODE_ENVIRONMENT = 0x400
PRIMARY_TOKEN_ACCESS = (win32con.TOKEN_QUERY | win32con.TOKEN_DUPLICATE | win32con.TOKEN_ASSIGN_PRIMARY
                        | win32con.TOKEN_ADJUST_DEFAULT | win32con.TOKEN_ADJUST_SESSIONID)


class _StartupInfo(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR), ("lpDesktop", wintypes.LPWSTR),
                ("lpTitle", wintypes.LPWSTR), ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD),
                ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD), ("dwXCountChars", wintypes.DWORD),
                ("dwYCountChars", wintypes.DWORD), ("dwFillAttribute", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD), ("lpReserved2", ctypes.c_void_p),
                ("hStdInput", wintypes.HANDLE), ("hStdOutput", wintypes.HANDLE), ("hStdError", wintypes.HANDLE)]


class _ProcessInformation(ctypes.Structure):
    _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE), ("dwProcessId", wintypes.DWORD),
                ("dwThreadId", wintypes.DWORD)]


def IsElevated() -> bool:
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    return bool(win32security.GetTokenInformation(token, win32security.TokenElevation))


def Run(args: list[str], cwd: str, timeoutSeconds: float) -> int:
    """The exit code. On timeout the child is killed and TimeoutError raised."""
    if not IsElevated():
        try:
            return subprocess.run(args, cwd=cwd, env=_RunAsInvoker(), timeout=timeoutSeconds, check=False,
                                  creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
        except subprocess.TimeoutExpired as error:
            raise TimeoutError(f"{args[0]} did not finish in {timeoutSeconds} s") from error
    processHandle = _StartWithShellToken(args, cwd)
    try:
        waited = win32event.WaitForSingleObject(processHandle, int(timeoutSeconds * 1000))
        if waited != win32event.WAIT_OBJECT_0:
            win32process.TerminateProcess(processHandle, 1)
            raise TimeoutError(f"{args[0]} did not finish in {timeoutSeconds} s")
        return win32process.GetExitCodeProcess(processHandle)
    finally:
        win32api.CloseHandle(processHandle)


def _RunAsInvoker() -> dict[str, str]:
    return {**os.environ, "__COMPAT_LAYER": "RunAsInvoker"}


def _ShellToken():
    shellWindow = ctypes.windll.user32.GetShellWindow()
    if not shellWindow:
        raise OSError("no shell window: nobody is logged on to this desktop")
    _threadId, shellPid = win32process.GetWindowThreadProcessId(shellWindow)
    shellProcess = win32api.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, shellPid)
    shellToken = win32security.OpenProcessToken(shellProcess, win32con.TOKEN_DUPLICATE)
    return win32security.DuplicateTokenEx(shellToken, win32security.SecurityImpersonation, PRIMARY_TOKEN_ACCESS,
                                          win32security.TokenPrimary, None)


def _StartWithShellToken(args: list[str], cwd: str) -> int:
    """The new process's handle (the caller closes it)."""
    token = _ShellToken()
    startupInfo = _StartupInfo(cb=ctypes.sizeof(_StartupInfo))
    processInfo = _ProcessInformation()
    commandLine = ctypes.create_unicode_buffer(subprocess.list2cmdline(args))
    environment = ctypes.create_unicode_buffer(
        "".join(f"{name}={value}\0" for name, value in _RunAsInvoker().items()) + "\0")
    createProcess = ctypes.WinDLL("advapi32", use_last_error=True).CreateProcessWithTokenW
    createProcess.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD,
                              ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(_StartupInfo),
                              ctypes.POINTER(_ProcessInformation)]
    createProcess.restype = wintypes.BOOL
    if not createProcess(int(token), 0, None, commandLine, (subprocess.CREATE_NO_WINDOW | CREATE_UNICODE_ENVIRONMENT),
                         ctypes.addressof(environment), cwd,
                         ctypes.byref(startupInfo), ctypes.byref(processInfo)):
        raise ctypes.WinError(ctypes.get_last_error())
    win32api.CloseHandle(processInfo.hThread)
    return processInfo.hProcess

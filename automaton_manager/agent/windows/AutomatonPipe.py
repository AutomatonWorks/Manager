"""Client side of an automaton's remote settings pipe: one JSON request per connection, one JSON reply.

The pipe is message mode; a reply longer than one read comes in chunks while ReadFile reports ERROR_MORE_DATA.
The handle is overlapped so a running app that never answers costs at most timeoutMs instead of a hung agent.
The name comes from a manifest on disk, so only names of the automatons' own pipes are accepted.
"""

from __future__ import annotations

import json
import re
import time

import pywintypes
import win32con
import win32event
import win32file
import win32pipe

MAX_MESSAGE_BYTES = 64 * 1024
DEFAULT_TIMEOUT_MS = 5000
PIPE_NAME_PATTERN = re.compile(r"^\\\\\.\\pipe\\AutomatonWorks\.[A-Za-z0-9._-]+\.remote$")
ERROR_FILE_NOT_FOUND = 2
ERROR_PIPE_BUSY = 231
ERROR_MORE_DATA = 234
# the app closed its end mid-request, as it does while exiting: the same as no app listening
APP_GONE_ERRORS = (109, 232, 233)  # ERROR_BROKEN_PIPE, ERROR_NO_DATA, ERROR_PIPE_NOT_CONNECTED
# the agent runs elevated: the app answering on the pipe may identify it but never act as it
SECURITY_SQOS_PRESENT = 0x00100000
SECURITY_IDENTIFICATION = 0x00010000


class PipeError(Exception):
    pass


def SendRequest(pipeName: str, request: dict, timeoutMs: int = DEFAULT_TIMEOUT_MS) -> dict | None:
    """The app's reply, or None when no app listens on pipeName or it hangs up without replying.
    Raises PipeError on timeout or a bad reply."""
    if not PIPE_NAME_PATTERN.fullmatch(pipeName):
        raise ValueError(f"not an automaton pipe name: {pipeName!r}")
    deadline = time.monotonic() + (timeoutMs / 1000)
    handle = _Connect(pipeName, deadline)
    if handle is None:
        return None
    try:
        win32pipe.SetNamedPipeHandleState(handle, win32pipe.PIPE_READMODE_MESSAGE, None, None)
        _Write(handle, json.dumps(request, ensure_ascii=False).encode("utf-8"), deadline)
        raw = _ReadMessage(handle, deadline)
    except pywintypes.error as error:
        if error.winerror in APP_GONE_ERRORS:
            return None
        raise PipeError(f"pipe {pipeName}: {error.strerror}") from error
    finally:
        handle.Close()
    try:
        reply = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as error:
        raise PipeError(f"pipe {pipeName}: the reply is not JSON") from error
    if not isinstance(reply, dict):
        raise PipeError(f"pipe {pipeName}: the reply is not a JSON object")
    return reply


def _RemainingMs(deadline: float) -> int:
    return max(0, int((deadline - time.monotonic()) * 1000))


def _Connect(pipeName: str, deadline: float):
    while True:
        try:
            return win32file.CreateFile(
                pipeName, win32con.GENERIC_READ | win32con.GENERIC_WRITE, 0, None, win32con.OPEN_EXISTING,
                win32file.FILE_FLAG_OVERLAPPED | SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION, None)
        except pywintypes.error as error:
            if error.winerror == ERROR_FILE_NOT_FOUND:
                return None
            if error.winerror != ERROR_PIPE_BUSY:
                raise PipeError(f"pipe {pipeName}: {error.strerror}") from error
        remaining = _RemainingMs(deadline)
        # a wait of 0 means the pipe's default wait, not "do not wait"
        if remaining == 0:
            raise PipeError(f"pipe {pipeName}: busy until the timeout")
        try:
            win32pipe.WaitNamedPipe(pipeName, remaining)
        except pywintypes.error as error:
            if error.winerror == ERROR_FILE_NOT_FOUND:
                return None
            raise PipeError(f"pipe {pipeName}: busy until the timeout") from error


def _NewOverlapped() -> pywintypes.OVERLAPPED:
    overlapped = pywintypes.OVERLAPPED()
    overlapped.hEvent = win32event.CreateEvent(None, True, False, None)
    return overlapped


def _Await(handle, overlapped: pywintypes.OVERLAPPED, deadline: float) -> int:
    """Bytes moved by the overlapped operation. Raises pywintypes.error when it failed (ERROR_MORE_DATA included)."""
    if win32event.WaitForSingleObject(overlapped.hEvent, _RemainingMs(deadline)) != win32event.WAIT_OBJECT_0:
        win32file.CancelIo(handle)
        # the kernel may still be filling the buffer until the cancel lands
        try:
            win32file.GetOverlappedResult(handle, overlapped, True)
        except pywintypes.error:
            pass
        raise PipeError("the app did not answer in time")
    return win32file.GetOverlappedResult(handle, overlapped, False)


def _Write(handle, payload: bytes, deadline: float) -> None:
    overlapped = _NewOverlapped()
    win32file.WriteFile(handle, payload, overlapped)
    _Await(handle, overlapped, deadline)


def _ReadMessage(handle, deadline: float) -> bytes:
    chunks = []
    while True:
        overlapped = _NewOverlapped()
        buffer = win32file.AllocateReadBuffer(MAX_MESSAGE_BYTES)
        win32file.ReadFile(handle, buffer, overlapped)
        try:
            count = _Await(handle, overlapped, deadline)
        except pywintypes.error as error:
            if error.winerror != ERROR_MORE_DATA:
                raise
            chunks.append(bytes(buffer))
            continue
        chunks.append(bytes(buffer[:count]))
        return b"".join(chunks)

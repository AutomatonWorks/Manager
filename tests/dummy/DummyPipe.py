"""The dummy automaton's side of the remote pipe (commons' RemotePipe, cut down): one JSON request per connection, one
JSON reply, answered on a thread of its own. Only this machine gets in. It inherits the agent's elevation, so the
default access list (the user, elevated) is the agent's own and no integrity label is needed."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable

import pywintypes
import win32file
import win32gui
import win32pipe

PIPE_NAME = r"\\.\pipe\AutomatonWorks.DummyAutomaton.remote"
MAX_MESSAGE_BYTES = 64 * 1024
PIPE_REJECT_REMOTE_CLIENTS = 0x00000008
ERROR_PIPE_CONNECTED = 535


def WindowOpen(title: str) -> bool:
    return win32gui.FindWindow(None, title) != 0


def _Reply(handler: Callable[[object], dict], message: bytes) -> dict:
    try:
        request = json.loads(message.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return {"ok": False, "error": "bad_request", "detail": "not json"}
    return handler(request)


def _Serve(handle, handler: Callable[[object], dict]) -> None:
    while True:
        try:
            win32pipe.ConnectNamedPipe(handle, None)
        except pywintypes.error as error:
            if error.winerror != ERROR_PIPE_CONNECTED:
                continue
        try:
            _result, message = win32file.ReadFile(handle, MAX_MESSAGE_BYTES)
            reply = _Reply(handler, bytes(message))
            win32file.WriteFile(handle, json.dumps(reply).encode("utf-8"))
            win32file.FlushFileBuffers(handle)
        except pywintypes.error:
            # the client left before the reply
            pass
        win32pipe.DisconnectNamedPipe(handle)


def Serve(handler: Callable[[object], dict]) -> None:
    handle = win32pipe.CreateNamedPipe(
        PIPE_NAME, win32pipe.PIPE_ACCESS_DUPLEX,
        win32pipe.PIPE_TYPE_MESSAGE | win32pipe.PIPE_READMODE_MESSAGE | win32pipe.PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS,
        1, MAX_MESSAGE_BYTES, MAX_MESSAGE_BYTES, 0, None)
    threading.Thread(target=_Serve, args=(handle, handler), name="dummy-pipe", daemon=True).start()

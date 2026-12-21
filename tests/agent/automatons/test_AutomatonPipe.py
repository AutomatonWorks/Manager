"""AutomatonPipe against a real pipe server in this process: replies, chunked long replies, no listener, bad names."""

from __future__ import annotations

import json
import sys
import threading
import uuid
from collections.abc import Callable, Iterator

import pytest

if sys.platform != "win32":
    pytest.skip("named pipes are Windows only", allow_module_level=True)

import win32file
import win32pipe

from automaton_manager.agent.windows import AutomatonPipe
from automaton_manager.agent.windows.AutomatonPipe import PipeError, SendRequest

BUFFER_BYTES = 64 * 1024


def _UniqueName() -> str:
    return rf"\\.\pipe\AutomatonWorks.Test-{uuid.uuid4().hex}.remote"


class FakeAutomaton:
    """Answers one connection with answer(request bytes) -> reply bytes, or never when answer is None.
    An answer that returns None hangs up without replying."""

    def __init__(self, answer: Callable[[bytes], bytes] | None) -> None:
        self.name = _UniqueName()
        self.answer = answer
        self.released = threading.Event()
        self._handle = win32pipe.CreateNamedPipe(
            self.name, win32pipe.PIPE_ACCESS_DUPLEX,
            (win32pipe.PIPE_TYPE_MESSAGE | win32pipe.PIPE_READMODE_MESSAGE | win32pipe.PIPE_WAIT),
            1, BUFFER_BYTES, BUFFER_BYTES, 0, None)
        self._thread = threading.Thread(target=self._Serve, daemon=True)
        self._thread.start()

    def _Serve(self) -> None:
        win32pipe.ConnectNamedPipe(self._handle, None)
        _result, request = win32file.ReadFile(self._handle, BUFFER_BYTES)
        if self.answer is None:
            self.released.wait(10)
        else:
            reply = self.answer(bytes(request))
            if reply is not None:
                win32file.WriteFile(self._handle, reply)
                win32file.FlushFileBuffers(self._handle)
        win32pipe.DisconnectNamedPipe(self._handle)

    def Close(self) -> None:
        self.released.set()
        self._thread.join(10)
        self._handle.Close()


@pytest.fixture(name="startAutomaton")
def StartAutomatonFixture() -> Iterator[Callable[[Callable[[bytes], bytes] | None], FakeAutomaton]]:
    started: list[FakeAutomaton] = []

    def Start(answer: Callable[[bytes], bytes] | None) -> FakeAutomaton:
        started.append(FakeAutomaton(answer))
        return started[-1]

    yield Start
    for automaton in started:
        automaton.Close()


def _Echo(request: bytes) -> bytes:
    return json.dumps({"ok": True, "echo": json.loads(request)}).encode("utf-8")


def test_ReplyComesBack(startAutomaton) -> None:
    automaton = startAutomaton(_Echo)
    request = {"op": "get", "keys": ["Alpha.Beta"], "note": "ñandú"}
    assert SendRequest(automaton.name, request) == {"ok": True, "echo": request}


def test_LongReplyIsReadInChunks(startAutomaton) -> None:
    filler = "x" * (3 * BUFFER_BYTES)
    automaton = startAutomaton(lambda _request: json.dumps({"ok": True, "filler": filler}).encode("utf-8"))
    reply = SendRequest(automaton.name, {"op": "get"})
    assert reply == {"ok": True, "filler": filler}


def test_NoListenerGivesNone() -> None:
    assert SendRequest(_UniqueName(), {"op": "get"}) is None


def test_AppHangingUpGivesNone(startAutomaton) -> None:
    automaton = startAutomaton(lambda _request: None)
    assert SendRequest(automaton.name, {"op": "status"}) is None


def test_ReplyThatIsNotJsonRaises(startAutomaton) -> None:
    automaton = startAutomaton(lambda _request: b"not json at all")
    with pytest.raises(PipeError, match="not JSON"):
        SendRequest(automaton.name, {"op": "get"})


def test_SilentAppTimesOut(startAutomaton) -> None:
    automaton = startAutomaton(None)
    with pytest.raises(PipeError, match="in time"):
        SendRequest(automaton.name, {"op": "get"}, timeoutMs=300)


@pytest.mark.parametrize("name", [
    r"\\.\pipe\Other.Test.remote",
    r"\\remotehost\pipe\AutomatonWorks.Test.remote",
    r"\\.\pipe\AutomatonWorks.Te st.remote",
    r"\\.\pipe\AutomatonWorks.Test.remote\extra",
    r"\\.\pipe\AutomatonWorks..remote",
])
def test_BadPipeNameIsRefused(name: str) -> None:
    with pytest.raises(ValueError, match="not an automaton pipe name"):
        SendRequest(name, {"op": "get"})


def test_PatternAcceptsTheAutomatonsNames() -> None:
    assert AutomatonPipe.PIPE_NAME_PATTERN.fullmatch(r"\\.\pipe\AutomatonWorks.ZZZ-Automaton.remote")

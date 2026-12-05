"""Single-instance guard and control channel into the running desktop client (Ultra's windows/singleinstance.py).

A second launch should not start a new window; it should bring the already-running one back from the tray or the
minimized state and exit.

The mechanism is a loopback TCP control socket:
  - the running window binds the loopback address on CONTROL_PORT and listens;
  - a new launch connects and sends a verb:
      SHOW      bring the running window back to the foreground
      PING      detect-only, don't disturb it (--minimized autostart)
      RUNQUEUE  run the whole queue (the daily task's run-queue launch): the window takes it over, or answers BUSY
                while a run goes
  - the instance replies with a status word: OK, BUSY, or ERROR when its handler failed.

Loopback TCP is deliberately chosen over a window message or a named mutex: the app runs elevated, and a fresh
(non-elevated) launch must be able to reach it BEFORE elevating, so it skips a pointless UAC prompt on every
re-launch. UIPI blocks a low-integrity process from posting window messages to a high-integrity window, and sharing a
named mutex across integrity levels needs a custom security descriptor. A loopback socket has neither problem.

Its own port and magic, so it never answers for (or to) the old Ultra running beside it.
"""

from __future__ import annotations

import logging
import socket
import threading
from collections.abc import Callable

log = logging.getLogger("automaton_manager.desktop")

HOST = socket.inet_ntoa(socket.INADDR_LOOPBACK.to_bytes(4, "big"))
# Fixed private-range port, next to Ultra's. If some unrelated app already holds it, the guard degrades gracefully to
# "no single-instance" (bind fails, no listener).
CONTROL_PORT = 49748

MAGIC = b"AUTOMATONWORKS-MANAGER-SI"
TIMEOUT_SECONDS = 0.5
# generous next to "<magic> PING\n": a short read would slice a verb in half
BUFFER_SIZE = 64
LISTEN_BACKLOG = 4

VERB_SHOW = "SHOW"
VERB_PING = "PING"
VERB_RUNQUEUE = "RUNQUEUE"

REPLY_OK = "OK"
# RUNQUEUE while a run already goes: the scheduled one is skipped
REPLY_BUSY = "BUSY"
# the handler raised: the caller must not assume it was taken care of
REPLY_ERROR = "ERROR"

type Handler = Callable[[], str]


def SendVerb(verb: str, timeout: float = TIMEOUT_SECONDS) -> str:
    """Sends a control verb to a running instance and returns its reply word, or "" when nothing is listening."""
    try:
        with socket.create_connection((HOST, CONTROL_PORT), timeout=timeout) as connection:
            connection.settimeout(timeout)
            connection.sendall(MAGIC + b" " + verb.encode("ascii") + b"\n")
            reply = connection.recv(BUFFER_SIZE)
    except OSError:
        return ""
    if not reply.startswith(MAGIC):
        return ""
    return reply[len(MAGIC):].strip().decode("ascii", "replace")


def SignalExisting(show: bool = True, timeout: float = TIMEOUT_SECONDS) -> bool:
    """True if a running instance answered, meaning this process should exit instead of opening a second window.
    `show` brings that instance to the foreground; False only probes (the --minimized autostart must not pop the
    window out of the tray)."""
    return bool(SendVerb(VERB_SHOW if show else VERB_PING, timeout))


class InstanceListener:
    """Loopback control listener owned by the running window. `handlers` maps a verb to a callable returning the
    reply word. Handlers run on the listener thread, so anything touching the UI must marshal onto the GUI thread
    itself. An unhandled verb (PING) just answers OK."""

    def __init__(self, handlers: dict[str, Handler]) -> None:
        self._handlers = handlers
        self._socket: socket.socket | None = None
        self._thread: threading.Thread | None = None

    def Start(self) -> bool:
        """Binds the control port. False (without raising) if the port is already taken: either another instance
        beat us in a launch race, or an unrelated app holds it; the caller just runs without the guard."""
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # No SO_REUSEADDR on purpose: on Windows it would let a second bind succeed on the same port, defeating the
        # "already running" detection.
        try:
            server.bind((HOST, CONTROL_PORT))
            server.listen(LISTEN_BACKLOG)
        except OSError:
            server.close()
            return False
        self._socket = server
        self._thread = threading.Thread(target=self._Serve, args=(server,), name="manager-single-instance",
                                        daemon=True)
        self._thread.start()
        return True

    def _Serve(self, server: socket.socket) -> None:
        while True:
            try:
                connection, _address = server.accept()
            except OSError:
                # socket closed by Stop()
                return
            with connection:
                try:
                    connection.settimeout(TIMEOUT_SECONDS)
                    data = connection.recv(BUFFER_SIZE)
                    if not data.startswith(MAGIC):
                        continue
                    verb = data[len(MAGIC):].strip().decode("ascii", "replace")
                    connection.sendall(MAGIC + b" " + self._Reply(verb).encode("ascii") + b"\n")
                except OSError:
                    pass

    def _Reply(self, verb: str) -> str:
        handler = self._handlers.get(verb)
        if handler is None:
            return REPLY_OK
        try:
            return handler()
        except Exception:
            # a handler blowing up must not kill the listener thread: that would silently drop the single-instance
            # guard for the rest of the session
            log.exception("single-instance handler for %s failed", verb)
            return REPLY_ERROR

    def Stop(self) -> None:
        server, self._socket = self._socket, None
        if server is not None:
            try:
                server.close()
            except OSError:
                pass

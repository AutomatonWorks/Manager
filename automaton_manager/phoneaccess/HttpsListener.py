"""The second, HTTPS listener: the same FastAPI app on every interface with the phone access certificate, next to
the plain HTTP one. Port 443 first, 8443 when 443 cannot be bound (taken, or no rights to a low port as in the
container). The socket is bound here, before uvicorn sees it, so a busy port is a plain OSError rather than
uvicorn's sys.exit.

A renewed certificate reaches new connections by loading it into the same SSLContext; open ones keep theirs."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import socket
import sys
from collections.abc import Generator
from pathlib import Path

import uvicorn
from fastapi import FastAPI

log = logging.getLogger("automaton_manager.phoneaccess")

PORTS = (443, 8443)
ALL_INTERFACES = "0.0.0.0"
SHUTDOWN_TIMEOUT_SECONDS = 3
START_TIMEOUT_SECONDS = 10


class PortsBusy(Exception):
    pass


class _ListenerServer(uvicorn.Server):
    # the main server owns Ctrl+C and SIGTERM: this one stops when the app's lifespan ends, and taking the signal
    # handlers would leave the main server deaf to them
    @contextlib.contextmanager
    def capture_signals(self) -> Generator[None]:
        yield


def _Bind(host: str, port: int) -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # Linux: rebinding right after a stop would otherwise wait out TIME_WAIT; on Windows the same flag would let
        # another process share the port
        if sys.platform != "win32":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
        sock.listen(128)
    except OSError:
        sock.close()
        raise
    return sock


class HttpsListener:
    def __init__(self, app: FastAPI, host: str = ALL_INTERFACES, ports: tuple[int, ...] = PORTS) -> None:
        self._app = app
        self._host = host
        self._ports = ports
        # the port it is meant to use (443); any other is the fallback
        self.firstPort = ports[0]
        self._server: _ListenerServer | None = None
        self._task: asyncio.Task | None = None
        self._paths: tuple[Path, Path] | None = None
        self.port = 0

    def _BindFirstFree(self) -> tuple[socket.socket, int]:
        for port in self._ports:
            try:
                return _Bind(self._host, port), port
            except OSError as error:
                log.info("HTTPS listener cannot use port %d: %s", port, error)
        raise PortsBusy(f"none of the ports {self._ports} could be bound")

    async def Start(self, certPath: Path, keyPath: Path) -> int:
        """Stops a running listener first; returns the port bound. Raises PortsBusy."""
        await self.Stop()
        sock, port = self._BindFirstFree()
        config = uvicorn.Config(self._app, ssl_certfile=str(certPath), ssl_keyfile=str(keyPath), lifespan="off",
                                log_config=None, proxy_headers=False,
                                timeout_graceful_shutdown=SHUTDOWN_TIMEOUT_SECONDS)
        server = _ListenerServer(config)
        task = asyncio.create_task(server.serve(sockets=[sock]))
        async with asyncio.timeout(START_TIMEOUT_SECONDS):
            while (not server.started) and (not task.done()):
                await asyncio.sleep(0.02)
        if not server.started:
            sock.close()
            raise PortsBusy(f"the HTTPS listener did not start on {port}")
        self._server, self._task, self._paths, self.port = server, task, (certPath, keyPath), port
        log.info("HTTPS listener on port %d", port)
        return port

    def Reload(self) -> None:
        """Loads the certificate files again into the live SSLContext."""
        if (self._server is None) or (self._paths is None) or (self._server.config.ssl is None):
            return
        certPath, keyPath = self._paths
        self._server.config.ssl.load_cert_chain(str(certPath), str(keyPath))

    @property
    def running(self) -> bool:
        return (self._task is not None) and (not self._task.done())

    async def Stop(self) -> None:
        server, task = self._server, self._task
        self._server, self._task, self.port = None, None, 0
        if (server is None) or (task is None):
            return
        server.should_exit = True
        with contextlib.suppress(asyncio.CancelledError, SystemExit):
            await task

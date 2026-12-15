"""What the wizard talks to: the server's phone access service, in this process (standalone, LocalLink) or over HTTP
on the paired server (RemoteLink.RemoteLink). Both are blocking and give the same Status JSON; the wizard calls them
from worker threads only."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Protocol

from automaton_manager.desktop.phoneaccess import Strings

CALL_TIMEOUT_SECONDS = 20


class LinkFailed(Exception):
    """The service could not be reached or refused the call; the message says why."""


class BadAddress(LinkFailed):
    """The service refused the address; the message is shown as-is."""


class SetupRunning(LinkFailed):
    pass


class ServiceLink(Protocol):
    remote: bool

    def Status(self) -> dict: ...

    def SaveAddress(self, url: str) -> None: ...

    def StartDdns(self, provider: str, name: str, token: str, ip: str) -> None: ...

    def TurnOff(self) -> None: ...

    def NewNonce(self) -> str: ...

    def NonceSeen(self, nonce: str) -> bool: ...


# the service's own exceptions, by name: the desktop never imports the server's package for two classes
SERVICE_ERRORS = {"BadAddress": BadAddress, "SetupRunning": SetupRunning}


class LocalLink:
    """The in-process server of the standalone desktop app; `backend.RunningServer()` gives its context and loop."""

    remote = False

    def __init__(self, backend) -> None:
        self.backend = backend

    def _Call[T](self, call: Callable[[object], T]) -> T:
        running = self.backend.RunningServer()
        if running is None:
            raise LinkFailed(Strings.LOCAL_SERVER_DOWN)
        context, loop = running

        async def OnLoop():
            result = call(context.phoneAccess)
            return (await result) if asyncio.iscoroutine(result) else result

        try:
            return asyncio.run_coroutine_threadsafe(OnLoop(), loop).result(CALL_TIMEOUT_SECONDS)
        except LinkFailed:
            raise
        except Exception as error:
            raise SERVICE_ERRORS.get(type(error).__name__, LinkFailed)(str(error)) from error

    def Status(self) -> dict:
        return self._Call(lambda service: service.Status())

    def SaveAddress(self, url: str) -> None:
        self._Call(lambda service: service.SaveAddress(url))

    def StartDdns(self, provider: str, name: str, token: str, ip: str) -> None:
        self._Call(lambda service: service.StartDdns(provider, name, token, ip))

    def TurnOff(self) -> None:
        self._Call(lambda service: service.TurnOff())

    def NewNonce(self) -> str:
        return self._Call(lambda service: service.NewNonce())

    def NonceSeen(self, nonce: str) -> bool:
        return self._Call(lambda service: service.NonceSeen(nonce))

"""The phone access service of the paired server, over its HTTP routes. The server takes this PC's agent token (the
one pairing handed out) as a bearer token on its /api/phone-access routes, so no dashboard login is needed."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from urllib.parse import quote

from automaton_manager.desktop.phoneaccess.ServiceLink import BadAddress, LinkFailed, SetupRunning

TIMEOUT_SECONDS = 15
HEALTH_TIMEOUT_SECONDS = 4

type Opener = Callable[[urllib.request.Request, float], object]


def DefaultOpen(request: urllib.request.Request, timeout: float):
    return urllib.request.urlopen(request, timeout=timeout)


def _Detail(error: urllib.error.HTTPError) -> str:
    try:
        detail = json.loads(error.read().decode()).get("detail")
    except (ValueError, AttributeError, OSError):
        detail = None
    return detail if isinstance(detail, str) else f"HTTP {error.code}"


def FetchHealth(webUrl: str, opener: Opener = DefaultOpen) -> dict:
    """The server's open GET /api/health; OSError when it does not answer."""
    request = urllib.request.Request(f"{webUrl}api/health")
    try:
        with opener(request, HEALTH_TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode())
    except ValueError as error:
        raise OSError(f"not a manager's answer: {error}") from error


def Answers(webUrl: str, opener: Opener = DefaultOpen) -> bool:
    try:
        FetchHealth(webUrl, opener)
    except OSError:
        return False
    return True


class RemoteLink:
    remote = True

    def __init__(self, webUrl: str, agentToken: str, opener: Opener = DefaultOpen) -> None:
        # ends in "/" (Backend.WebUrl)
        self.webUrl = webUrl
        self.agentToken = agentToken
        self.opener = opener

    def _Json(self, method: str, path: str, body: dict | None = None) -> dict:
        data = None if (body is None) else json.dumps(body).encode()
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.agentToken}"}
        request = urllib.request.Request(f"{self.webUrl}{path}", data=data, method=method, headers=headers)
        try:
            with self.opener(request, TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode() or "{}")
        except urllib.error.HTTPError as error:
            raise _Refusal(error) from error
        except OSError as error:
            raise LinkFailed(str(getattr(error, "reason", error))) from error
        except ValueError as error:
            raise LinkFailed(f"not a manager's answer: {error}") from error

    def Status(self) -> dict:
        return self._Json("GET", "api/phone-access")

    def SaveAddress(self, url: str) -> None:
        self._Json("PUT", "api/phone-access/address", {"url": url})

    def StartDdns(self, provider: str, name: str, token: str, ip: str) -> None:
        self._Json("POST", "api/phone-access/ddns", {"provider": provider, "name": name, "token": token, "ip": ip})

    def TurnOff(self) -> None:
        self._Json("DELETE", "api/phone-access")

    def NewNonce(self) -> str:
        return str(self._Json("POST", "api/phone-access/nonce")["nonce"])

    def NonceSeen(self, nonce: str) -> bool:
        return bool(self._Json("GET", f"api/phone-access/nonce/{quote(nonce, safe='')}").get("phoneSeen"))


def _Refusal(error: urllib.error.HTTPError) -> LinkFailed:
    kinds = {400: BadAddress, 409: SetupRunning}
    return kinds.get(error.code, LinkFailed)(_Detail(error))

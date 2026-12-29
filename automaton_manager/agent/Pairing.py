"""Joining a remote manager with a PIN (routes.Pair on the server): ask, show the PIN, poll until the dashboard
approves. Used by the desktop client's window and by `automaton-manager pair`. Plain urllib, blocking: callers run
it off their UI thread."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import quote, urlsplit

POLL_SECONDS = 2.0
TIMEOUT_SECONDS = 10.0
# polls that fail to reach the server in a row before giving up: a blip mid-wait should not end the pairing
MAX_POLL_FAILURES = 5


@dataclass(frozen=True)
class PairResult:
    # ws(s)://host[:port]/ws/agent
    agentUrl: str
    agentToken: str


class PairingFailed(Exception):
    """The message is shown to the user as-is."""


def NormalizeServerUrl(text: str) -> str:
    """A bare host gets https://; http://host:port is kept; any path goes (a pasted /ws/agent, a trailing slash).
    A ws(s):// address becomes its http(s) twin."""
    text = text.strip()
    if "://" not in text:
        text = f"https://{text}"
    parts = urlsplit(text)
    scheme = {"ws": "http", "wss": "https"}.get(parts.scheme.lower(), parts.scheme.lower())
    if (scheme not in ("http", "https")) or (parts.netloc == ""):
        raise PairingFailed(f"{text} is not a server address.")
    return f"{scheme}://{parts.netloc}"


def _AgentUrl(serverUrl: str, agentPath: str) -> str:
    parts = urlsplit(serverUrl)
    scheme = "wss" if (parts.scheme == "https") else "ws"
    return f"{scheme}://{parts.netloc}{agentPath}"


def ErrorDetail(error: urllib.error.HTTPError) -> str:
    try:
        detail = json.loads(error.read().decode()).get("detail")
    except (ValueError, AttributeError, OSError):
        detail = None
    return detail if isinstance(detail, str) else f"HTTP {error.code}"


def _Call(url: str, body: dict | None = None) -> dict:
    data = None if (body is None) else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method="GET" if (body is None) else "POST",
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode())


def _Ask(serverUrl: str, clientId: str, name: str) -> dict:
    try:
        return _Call(f"{serverUrl}/api/pair/request", {"clientId": clientId, "name": name})
    except urllib.error.HTTPError as error:
        raise PairingFailed(f"The server refused: {ErrorDetail(error)}") from None
    except (OSError, ValueError) as error:
        raise PairingFailed(f"Cannot reach {serverUrl}: {error}") from None


def _PollOnce(pollUrl: str, failures: int) -> tuple[dict | None, int]:
    """The server's answer and the failures in a row so far; None while it cannot be reached."""
    try:
        return _Call(pollUrl), 0
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise PairingFailed("The server forgot this request. Ask again.") from None
        raise PairingFailed(f"The server refused: {ErrorDetail(error)}") from None
    except (OSError, ValueError) as error:
        if (failures + 1) >= MAX_POLL_FAILURES:
            raise PairingFailed(f"Lost the server while waiting: {error}") from None
        return None, failures + 1


def _Withdraw(pollUrl: str) -> None:
    """Cancelled here: the request leaves the dashboard at once instead of waiting out its 10 minutes. Best effort,
    the server forgets it on its own anyway."""
    request = urllib.request.Request(pollUrl, method="DELETE")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS):
            pass
    except (OSError, ValueError):
        pass


def RequestPairing(serverUrl: str, clientId: str, name: str, onPin: Callable[[str], None],
                   cancel: threading.Event) -> PairResult | None:
    """Blocking. Calls onPin(pin) once the server answered, then polls until approved (returns PairResult), cancel
    set (returns None), or rejected/expired/unreachable (raises PairingFailed)."""
    serverUrl = NormalizeServerUrl(serverUrl)
    asked = _Ask(serverUrl, clientId, name)
    onPin(str(asked["pin"]))
    pollUrl = f"{serverUrl}/api/pair/request/{quote(str(asked['pollId']), safe='')}"
    failures = 0
    while not cancel.wait(POLL_SECONDS):
        answer, failures = _PollOnce(pollUrl, failures)
        state = None if (answer is None) else answer.get("state")
        if state == "approved":
            return PairResult(agentUrl=_AgentUrl(serverUrl, answer["agentPath"]), agentToken=answer["agentToken"])
        if state == "rejected":
            raise PairingFailed("The request was rejected on the dashboard.")
        if state == "expired":
            raise PairingFailed("Nobody approved it in time. Ask again.")
    _Withdraw(pollUrl)
    return None

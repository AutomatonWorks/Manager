"""How phone access reaches the DNS providers, Let's Encrypt and the public DNS: one synchronous call, handed in as an
HttpSend so tests answer it themselves and never touch the network. Callers run it in a worker thread."""

from __future__ import annotations

import asyncio
import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field

CALL_TIMEOUT_SECONDS = 20
USER_AGENT = "AutomatonManager-PhoneAccess"


class Unreachable(Exception):
    """No answer at all: no network, a refused connection, a timeout, a broken reply."""


@dataclass
class HttpReply:
    status: int
    body: bytes = b""
    # header names in lower case
    headers: dict[str, str] = field(default_factory=dict)

    def Json(self) -> object:
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return None

    def Text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


# (method, url, body or None, headers) -> the reply, whatever its status; raises Unreachable
type HttpSend = Callable[[str, str, bytes | None, dict[str, str]], HttpReply]


def SendRequest(method: str, url: str, body: bytes | None, headers: dict[str, str]) -> HttpReply:
    request = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT, **headers}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=CALL_TIMEOUT_SECONDS) as response:
            return HttpReply(response.status, response.read(), _Headers(response.headers.items()))
    except urllib.error.HTTPError as error:
        return HttpReply(error.code, error.read(), _Headers(error.headers.items()))
    except (OSError, http.client.HTTPException) as error:
        raise Unreachable(f"{method} {url.split('?')[0]}: {error}") from error


def _Headers(items: list[tuple[str, str]]) -> dict[str, str]:
    return {name.lower(): value for name, value in items}


async def Call(send: HttpSend, method: str, url: str, body: bytes | None = None,
               headers: dict[str, str] | None = None) -> HttpReply:
    return await asyncio.to_thread(send, method, url, body, headers or {})


async def CallJson(send: HttpSend, method: str, url: str, payload: object, headers: dict[str, str]) -> HttpReply:
    return await Call(send, method, url, json.dumps(payload).encode("utf-8"),
                      {**headers, "Content-Type": "application/json"})

"""The door in front of the API. Every /api request but OPEN_ROUTES needs a live session cookie (401 otherwise), and
any write whose Origin is another site is refused (403) whatever its cookie. The web app's files stay open so the
login page can load; the agent socket has its own token (routes.AgentSocket)."""

from __future__ import annotations

import secrets
from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

from fastapi import Request, Response
from fastapi.responses import JSONResponse

from automaton_manager.server import ServerContext

SESSION_COOKIE = "am_session"
OPEN_ROUTES = {("GET", "/api/health"), ("GET", "/api/auth"), ("POST", "/api/auth/setup"), ("POST", "/api/auth/login"),
               ("POST", "/api/pair/request")}
# open routes ending in one more path segment: a PC that asked to pair polls or cancels its request by its secret id
# (routes.Pair); a phone or the desktop proves it reaches this server with a nonce it was given (routes.PhoneAccess)
OPEN_PREFIXES = {("GET", "/api/pair/request/"), ("DELETE", "/api/pair/request/"),
                 ("GET", "/api/phone-access/probe/"), ("GET", "/api/phone-access/hello/")}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
PAIRED_PC_PREFIX = "/api/phone-access"


def _ForeignOrigin(request: Request) -> bool:
    """A browser names the page a write comes from; a missing Origin is a non-browser client (curl, the desktop
    app), which SameSite cookies already keep from riding on someone's session."""
    origin = request.headers.get("origin")
    if origin is None:
        return False
    return urlsplit(origin).netloc != request.headers.get("host", "")


def PeerAddress(request: Request) -> str:
    """The direct peer, never X-Forwarded-For (uvicorn's proxy headers are off): a guesser who could pick the
    address would get a fresh set of attempts each time. Behind a proxy every client shares the proxy's."""
    return request.client.host if request.client else "?"


def _IsOpen(method: str, path: str) -> bool:
    if (method, path) in OPEN_ROUTES:
        return True
    for openMethod, prefix in OPEN_PREFIXES:
        rest = path.removeprefix(prefix)
        if (method == openMethod) and (rest != path) and (rest != "") and ("/" not in rest):
            return True
    return False


def _PairedPc(request: Request, agentToken: str) -> bool:
    """A paired PC's desktop app sets up phone access with its agent token instead of the dashboard login."""
    if (agentToken == "") or not request.url.path.startswith(PAIRED_PC_PREFIX):
        return False
    presented = request.headers.get("authorization", "")
    if not presented.startswith("Bearer "):
        return False
    return secrets.compare_digest(presented.removeprefix("Bearer ").encode(), agentToken.encode())


async def AuthGate(request: Request, callNext: Callable[[Request], Awaitable[Response]]) -> Response:
    path = request.url.path
    if (request.method not in SAFE_METHODS) and _ForeignOrigin(request):
        return JSONResponse({"detail": "cross-site request refused"}, status_code=403)
    if path.startswith("/api/") and not _IsOpen(request.method, path):
        context = ServerContext.FromRequest(request)
        if _PairedPc(request, context.config.agentToken):
            return await callNext(request)
        if not context.sessions.IsValid(request.cookies.get(SESSION_COOKIE, "")):
            return JSONResponse({"detail": "login required"}, status_code=401)
    return await callNext(request)

"""Dashboard login by email and password. The first user comes from the open setup page (whoever comes first, as in
Ultra); after that, login, logout and change. Forgotten password: `automaton-manager reset-password` on the server
(auth.Reset).

  GET  /api/auth           -> {setupRequired, loggedIn, email}
  POST /api/auth/setup     {email, password}    -> {ok}, sets the cookie; 409 once a user exists
  POST /api/auth/login     {email, password}    -> {ok}, sets the cookie; 401 wrong, 429 locked out
  POST /api/auth/logout                         -> {ok}, ends this session
  PUT  /api/auth/password  {current, password}  -> {ok}, ends the user's other sessions and sets a fresh cookie
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator

from automaton_manager.auth import UserStore
from automaton_manager.server import ServerContext
from automaton_manager.server.AuthGate import SESSION_COOKIE

log = logging.getLogger("automaton_manager.server")

router = APIRouter()

SESSION_COOKIE_SECONDS = 30 * 86400
MAX_FIELD = 1024
WRONG_LOGIN = "wrong email or password"
# two setups racing must not both win
_setupLock = threading.Lock()


class SetupBody(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(min_length=UserStore.MIN_LENGTH, max_length=MAX_FIELD)

    @field_validator("email")
    @classmethod
    def _Email(cls, value: str) -> str:
        return UserStore.NormalizedEmail(value)


class LoginBody(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=MAX_FIELD)


class ChangeBody(BaseModel):
    current: str = Field(max_length=MAX_FIELD)
    password: str = Field(min_length=UserStore.MIN_LENGTH, max_length=MAX_FIELD)


def _Address(request: Request) -> str:
    # the direct peer, never X-Forwarded-For (uvicorn's proxy headers are off): a guesser who could pick the
    # address would get a fresh set of attempts each time. Behind a proxy every login shares the proxy's.
    return request.client.host if request.client else "?"


def _OverHttps(request: Request) -> bool:
    """HTTPS is the user's choice: straight to the manager, or through a reverse proxy that says so in
    X-Forwarded-Proto. Nothing about the proxy is configured; a client faking the header only stops its own browser
    from sending the cookie back over plain HTTP."""
    return (request.url.scheme == "https") or (request.headers.get("x-forwarded-proto", "").lower() == "https")


def _StartSession(request: Request, response: Response, userId: str) -> None:
    sessionToken = ServerContext.FromRequest(request).sessions.Create(userId)
    response.set_cookie(SESSION_COOKIE, sessionToken, max_age=SESSION_COOKIE_SECONDS, path="/", httponly=True,
                        samesite="strict", secure=_OverHttps(request))


def _SessionUser(request: Request) -> str | None:
    return ServerContext.FromRequest(request).sessions.UserFor(request.cookies.get(SESSION_COOKIE, ""))


def _Throttled[Result](request: Request, check: Callable[[], Result | None]) -> Result:
    """Runs a credentials check: 429 while the address is locked out (before the check, or a locked-out guesser
    would still learn the answer), 401 when it fails."""
    context = ServerContext.FromRequest(request)
    address = _Address(request)
    wait = context.throttle.RetryAfter(address)
    if wait:
        log.warning("dashboard login refused: too many failures from %s", address)
        raise HTTPException(429, f"Too many wrong passwords, try again in {(wait + 59) // 60} min.",
                            headers={"Retry-After": str(wait)})
    result = check()
    if result is None:
        context.throttle.Failed(address)
        log.warning("dashboard login failed from %s", address)
        raise HTTPException(401, WRONG_LOGIN)
    context.throttle.Succeeded(address)
    return result


@router.get("/api/auth")
def AuthState(request: Request) -> dict:
    dataDir = ServerContext.FromRequest(request).dataDir
    userId = _SessionUser(request)
    return {"setupRequired": not UserStore.IsSetUp(dataDir), "loggedIn": userId is not None,
            "email": UserStore.EmailOf(dataDir, userId) if (userId is not None) else None}


@router.post("/api/auth/setup")
def Setup(body: SetupBody, request: Request, response: Response) -> dict:
    dataDir = ServerContext.FromRequest(request).dataDir
    with _setupLock:
        if UserStore.IsSetUp(dataDir):
            raise HTTPException(409, "the dashboard is already set up")
        userId = UserStore.CreateFirst(dataDir, body.email, body.password)
    log.info("dashboard user set up from %s", _Address(request))
    _StartSession(request, response, userId)
    return {"ok": True}


@router.post("/api/auth/login")
def Login(body: LoginBody, request: Request, response: Response) -> dict:
    dataDir = ServerContext.FromRequest(request).dataDir
    userId = _Throttled(request, lambda: UserStore.Authenticate(dataDir, body.email, body.password))
    _StartSession(request, response, userId)
    log.info("dashboard login from %s", _Address(request))
    return {"ok": True}


@router.post("/api/auth/logout")
def Logout(request: Request, response: Response) -> dict:
    ServerContext.FromRequest(request).sessions.Revoke(request.cookies.get(SESSION_COOKIE, ""))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.put("/api/auth/password")
def ChangePassword(body: ChangeBody, request: Request, response: Response) -> dict:
    context = ServerContext.FromRequest(request)
    # the gate already checked the session; the user is whoever it belongs to
    userId = _SessionUser(request) or ""
    _Throttled(request, lambda: True if UserStore.CheckPassword(context.dataDir, userId, body.current) else None)
    UserStore.SetPassword(context.dataDir, userId, body.password)
    context.sessions.RevokeUser(userId)
    _StartSession(request, response, userId)
    log.info("dashboard password changed from %s; the user's other sessions ended", _Address(request))
    return {"ok": True}

"""Dashboard login. The first password is set from the open setup page (whoever comes first, as in Ultra); after
that, login, logout and change. Forgotten password: `automaton-manager reset-password` on the server (auth.Reset).

  GET  /api/auth           -> {setupRequired, loggedIn}
  POST /api/auth/setup     {password}           -> {ok}, sets the cookie; 409 once a password exists
  POST /api/auth/login     {password}           -> {ok}, sets the cookie; 401 wrong, 429 locked out
  POST /api/auth/logout                         -> {ok}, ends this session
  PUT  /api/auth/password  {current, password}  -> {ok}, ends every session and sets a fresh cookie
"""

from __future__ import annotations

import logging
import threading

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from automaton_manager.auth import PasswordStore
from automaton_manager.server import ServerContext
from automaton_manager.server.AuthGate import SESSION_COOKIE

log = logging.getLogger("automaton_manager.server")

router = APIRouter()

SESSION_COOKIE_SECONDS = 30 * 86400
# two setups racing must not both win
_setupLock = threading.Lock()


class PasswordBody(BaseModel):
    password: str = Field(min_length=PasswordStore.MIN_LENGTH, max_length=1024)


class LoginBody(BaseModel):
    password: str = Field(max_length=1024)


class ChangeBody(BaseModel):
    current: str = Field(max_length=1024)
    password: str = Field(min_length=PasswordStore.MIN_LENGTH, max_length=1024)


def _Address(request: Request) -> str:
    # the direct peer, never X-Forwarded-For (uvicorn's proxy headers are off): a guesser who could pick the
    # address would get a fresh set of attempts each time. Behind a proxy every login shares the proxy's.
    return request.client.host if request.client else "?"


def _OverHttps(request: Request) -> bool:
    """HTTPS is the user's choice: straight to the manager, or through a reverse proxy that says so in
    X-Forwarded-Proto. Nothing about the proxy is configured; a client faking the header only stops its own browser
    from sending the cookie back over plain HTTP."""
    return (request.url.scheme == "https") or (request.headers.get("x-forwarded-proto", "").lower() == "https")


def _StartSession(request: Request, response: Response) -> None:
    token = ServerContext.FromRequest(request).sessions.Create()
    response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_COOKIE_SECONDS, path="/", httponly=True,
                        samesite="strict", secure=_OverHttps(request))


def _CheckPassword(request: Request, password: str) -> None:
    """401 for a wrong password, 429 while the address is locked out (checked first, or a locked-out guesser would
    still learn the answer)."""
    context = ServerContext.FromRequest(request)
    address = _Address(request)
    wait = context.throttle.RetryAfter(address)
    if wait:
        log.warning("dashboard login refused: too many failures from %s", address)
        raise HTTPException(429, f"Too many wrong passwords, try again in {(wait + 59) // 60} min.",
                            headers={"Retry-After": str(wait)})
    if not PasswordStore.Verify(context.dataDir, password):
        context.throttle.Failed(address)
        log.warning("dashboard login failed from %s", address)
        raise HTTPException(401, "wrong password")
    context.throttle.Succeeded(address)


@router.get("/api/auth")
def AuthState(request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    return {"setupRequired": not PasswordStore.IsSet(context.dataDir),
            "loggedIn": context.sessions.IsValid(request.cookies.get(SESSION_COOKIE, ""))}


@router.post("/api/auth/setup")
def Setup(body: PasswordBody, request: Request, response: Response) -> dict:
    dataDir = ServerContext.FromRequest(request).dataDir
    with _setupLock:
        if PasswordStore.IsSet(dataDir):
            raise HTTPException(409, "a password is already set")
        PasswordStore.Set(dataDir, body.password)
    log.info("dashboard password set up from %s", _Address(request))
    _StartSession(request, response)
    return {"ok": True}


@router.post("/api/auth/login")
def Login(body: LoginBody, request: Request, response: Response) -> dict:
    _CheckPassword(request, body.password)
    _StartSession(request, response)
    log.info("dashboard login from %s", _Address(request))
    return {"ok": True}


@router.post("/api/auth/logout")
def Logout(request: Request, response: Response) -> dict:
    ServerContext.FromRequest(request).sessions.Revoke(request.cookies.get(SESSION_COOKIE, ""))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.put("/api/auth/password")
def ChangePassword(body: ChangeBody, request: Request, response: Response) -> dict:
    _CheckPassword(request, body.current)
    context = ServerContext.FromRequest(request)
    PasswordStore.Set(context.dataDir, body.password)
    context.sessions.RevokeAll()
    _StartSession(request, response)
    log.info("dashboard password changed from %s; every other session ended", _Address(request))
    return {"ok": True}

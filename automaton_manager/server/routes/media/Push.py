"""Browser push notifications, the header bell's routes. Like every /api route they need a session (server.AuthGate).

  GET  /api/push/key                                         -> {key}, the VAPID public key a browser subscribes with
  POST /api/push/subscribe   {subscription: {endpoint, keys}} -> {ok}; 422 outside the push services' hosts
  POST /api/push/unsubscribe {endpoint}                       -> {ok}
  POST /api/push/test                                         -> {ok, sent}; 400 when no browser took it
"""

from __future__ import annotations

import binascii
import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from automaton_manager.server import ServerContext
from automaton_manager.server.access.AuthGate import SESSION_COOKIE
from automaton_manager.webpush import Base64Url
from automaton_manager.webpush.PushServices import PushServiceAllowed

log = logging.getLogger("automaton_manager.server")

router = APIRouter()

MAX_ENDPOINT = 2048
MAX_KEY = 256
# an uncompressed P-256 point, and the auth secret RFC 8291 fixes at 16 bytes
P256DH_BYTES = 65
AUTH_BYTES = 16


def _CheckKey(value: str, length: int) -> str:
    try:
        decoded = Base64Url.Decode(value)
    except (binascii.Error, ValueError) as error:
        raise ValueError("not URL-safe base64") from error
    if len(decoded) != length:
        raise ValueError(f"must be {length} bytes")
    return value


class BrowserKeys(BaseModel):
    p256dh: str = Field(max_length=MAX_KEY)
    auth: str = Field(max_length=MAX_KEY)

    @field_validator("p256dh")
    @classmethod
    def _P256dh(cls, value: str) -> str:
        return _CheckKey(value, P256DH_BYTES)

    @field_validator("auth")
    @classmethod
    def _Auth(cls, value: str) -> str:
        return _CheckKey(value, AUTH_BYTES)


class Subscription(BaseModel):
    endpoint: str = Field(max_length=MAX_ENDPOINT)
    keys: BrowserKeys

    @field_validator("endpoint")
    @classmethod
    def _Endpoint(cls, value: str) -> str:
        if not PushServiceAllowed(value):
            raise ValueError("this browser's push service is not supported")
        return value


class SubscribeBody(BaseModel):
    subscription: Subscription


class UnsubscribeBody(BaseModel):
    endpoint: str = Field(max_length=MAX_ENDPOINT)


@router.get("/api/push/key")
def PublicKey(request: Request) -> dict:
    return {"key": ServerContext.FromRequest(request).push.PublicKey()}


@router.post("/api/push/subscribe")
def Subscribe(body: SubscribeBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    # the gate already checked the session; the subscription belongs to whoever it is
    userId = context.sessions.UserFor(request.cookies.get(SESSION_COOKIE, "")) or ""
    context.push.subscriptions.Add(body.subscription.model_dump(), userId)
    log.info("push subscription added (%d total)", len(context.push.subscriptions.All()))
    return {"ok": True}


@router.post("/api/push/unsubscribe")
def Unsubscribe(body: UnsubscribeBody, request: Request) -> dict:
    ServerContext.FromRequest(request).push.subscriptions.Remove({body.endpoint})
    return {"ok": True}


@router.post("/api/push/test")
def SendTest(request: Request) -> dict:
    sent = ServerContext.FromRequest(request).push.Notify("Automaton Manager", "Test notification - this works.")
    if sent == 0:
        raise HTTPException(400, "no browser got it: turn on the bell first, or the browser's push service refused it")
    return {"ok": True, "sent": sent}

"""Phone access (phoneaccess.PhoneAccessService), driven by the desktop wizard. Behind the login but for the three
marked open, which a phone or the desktop reach without one and which only ever confirm a nonce they already hold.

  GET    /api/phone-access                    -> the status (mode, url, provider, name, ip, port, certExpires,
                                                 renewError, setup)
  PUT    /api/phone-access/address  {url}     -> {ok}; 400 for an address that is not https
  POST   /api/phone-access/ddns     {provider, name, token, ip} -> 202 {ok}; 409 while a setup runs; 400 bad fields
  DELETE /api/phone-access                    -> {ok}
  POST   /api/phone-access/nonce              -> {nonce}
  GET    /api/phone-access/nonce/{nonce}      -> {phoneSeen}
  GET    /api/phone-access/probe/{nonce}      OPEN -> {ok: true}; 404 for an unknown nonce
  GET    /api/phone-access/hello/{nonce}      OPEN -> 303 to /, marking the nonce seen (the QR code's target)
  WS     /ws/probe                            OPEN -> sends {"ok": true} and closes
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request, WebSocket
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from automaton_manager.phoneaccess.PhoneAccessService import BadAddress, BadSetup, SetupRunning
from automaton_manager.server import ServerContext

log = logging.getLogger("automaton_manager.server")
router = APIRouter()

MAX_FIELD = 512


class AddressBody(BaseModel):
    url: str = Field(max_length=MAX_FIELD)


class DdnsBody(BaseModel):
    provider: str = Field(max_length=MAX_FIELD)
    name: str = Field(max_length=MAX_FIELD)
    token: str = Field(max_length=MAX_FIELD)
    ip: str = Field(default="", max_length=MAX_FIELD)


@router.get("/api/phone-access")
def Status(request: Request) -> dict:
    return ServerContext.FromRequest(request).phoneAccess.Status()


@router.put("/api/phone-access/address")
async def SaveAddress(body: AddressBody, request: Request) -> dict:
    try:
        await ServerContext.FromRequest(request).phoneAccess.SaveAddress(body.url)
    except BadAddress as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    log.info("phone access: address saved")
    return {"ok": True}


@router.post("/api/phone-access/ddns", status_code=202)
async def StartDdns(body: DdnsBody, request: Request) -> dict:
    try:
        await ServerContext.FromRequest(request).phoneAccess.StartDdns(body.provider, body.name, body.token, body.ip)
    except SetupRunning as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except BadSetup as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    log.info("phone access: %s setup started", body.provider)
    return {"ok": True}


@router.delete("/api/phone-access")
async def TurnOff(request: Request) -> dict:
    await ServerContext.FromRequest(request).phoneAccess.TurnOff()
    log.info("phone access turned off")
    return {"ok": True}


@router.post("/api/phone-access/nonce")
async def NewNonce(request: Request) -> dict:
    return {"nonce": await ServerContext.FromRequest(request).phoneAccess.NewNonce()}


@router.get("/api/phone-access/nonce/{nonce}")
def NonceSeen(nonce: str, request: Request) -> dict:
    return {"phoneSeen": ServerContext.FromRequest(request).phoneAccess.NonceSeen(nonce)}


@router.get("/api/phone-access/probe/{nonce}")
def Probe(nonce: str, request: Request) -> dict:
    if not ServerContext.FromRequest(request).phoneAccess.NonceKnown(nonce):
        raise HTTPException(status_code=404, detail="unknown nonce")
    return {"ok": True}


@router.get("/api/phone-access/hello/{nonce}")
def Hello(nonce: str, request: Request) -> RedirectResponse:
    # an unknown or expired nonce still lands on the dashboard: the phone's user only wants the page
    ServerContext.FromRequest(request).phoneAccess.MarkNonceSeen(nonce)
    return RedirectResponse("/", status_code=303)


@router.websocket("/ws/probe")
async def ProbeSocket(socket: WebSocket) -> None:
    await socket.accept()
    await socket.send_json({"ok": True})
    await socket.close()

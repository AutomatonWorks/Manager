"""Wake-on-LAN (Ultra's routes/wake.py): the Wake PC button and the MAC set per client on the dashboard.

  POST /api/clients/{clientId}/wake      -> {ok, mac}: the magic packet went to mac
  GET  /api/wol_macs                     -> {wolMacs: {clientId: MAC}}
  PUT  /api/clients/{clientId}/wol_mac   {mac} -> {ok, wolMacs}; "" clears it, back to the MAC the agent reports
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from pydantic import BaseModel

from automaton_manager.server import ServerContext
from automaton_manager.server.clients.WakeOnLan import WakeClient

log = logging.getLogger("automaton_manager.server")
router = APIRouter()


class WolMacBody(BaseModel):
    mac: str


@router.post("/api/clients/{clientId}/wake")
def Wake(clientId: str, request: Request) -> dict:
    mac = WakeClient(ServerContext.FromRequest(request), clientId)
    log.info("sent WoL magic packet to %s (%s)", clientId, mac)
    return {"ok": True, "mac": mac}


@router.get("/api/wol_macs")
def WolMacs(request: Request) -> dict:
    return {"wolMacs": ServerContext.FromRequest(request).config.wolMacs}


@router.put("/api/clients/{clientId}/wol_mac")
def SetWolMac(clientId: str, body: WolMacBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    mac = body.mac.strip()
    if mac:
        context.config.wolMacs[clientId] = mac
    else:
        context.config.wolMacs.pop(clientId, None)
    context.config.Save(context.dataDir)
    log.info("wolMac for %s set to %r", clientId, mac or "(cleared)")
    return {"ok": True, "wolMacs": context.config.wolMacs}

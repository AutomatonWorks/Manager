"""Wake-on-LAN (Ultra's manager/routes/wake.py, the packet half): the magic packet, and which MAC a client is woken
at. The manager must be on the same layer-2 segment as the client for the broadcast to reach it.

The MAC is the one set for the client on the dashboard (wolMacs in server.json) when there is one, else the one its
agent reported in its hello: that one can be a virtual adapter that never wakes the physical machine.
"""

from __future__ import annotations

import socket

from fastapi import HTTPException

from automaton_manager.server.ServerContext import ServerContext

# the limited broadcast address, every host on the segment
BROADCAST = socket.inet_ntoa(b"\xff" * 4)
PORT = 9
MAC_BYTES = 6
SYNC_STREAM = b"\xff" * 6
MAC_REPEATS = 16


def MagicPacket(mac: str) -> bytes:
    """Six 0xFF bytes, then the MAC sixteen times. ValueError when `mac` is not six bytes of hex."""
    raw = bytes.fromhex(mac.replace(":", "").replace("-", "").strip())
    if len(raw) != MAC_BYTES:
        raise ValueError(f"invalid MAC: {mac!r}")
    return SYNC_STREAM + (raw * MAC_REPEATS)


def Broadcast(packet: bytes) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        sender.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sender.sendto(packet, (BROADCAST, PORT))


def WakeClient(context: ServerContext, clientId: str) -> str:
    """Sends the magic packet; returns the MAC it went to. 400 with no MAC known, 502 when the packet could not go."""
    mac = context.config.wolMacs.get(clientId) or context.registry.MacFor(clientId)
    if not mac:
        raise HTTPException(400, "no MAC known for this client (set wolMacs, or has it connected?)")
    try:
        context.sendPacket(MagicPacket(mac))
    except (ValueError, OSError) as error:
        raise HTTPException(502, f"WoL failed: {error}") from error
    return mac

"""Live video of a PC's game window (Ultra's routes/webrtc.py signalling; the MJPEG relay is gone). The server only
relays the WebRTC offer and answer: the picture goes straight from the PC to the browser (server.VideoStreams).

  GET    /api/video/ice_servers                        -> {iceServers}: STUN/TURN for the browser's peer connection
  POST   /api/clients/{clientId}/video/offer           {sdp, type, automaton, fps, maxWidth, maxBitrate}
                                                       -> {streamId, sdp, type, iceServers}
  DELETE /api/clients/{clientId}/video/{streamId}      -> {ok}: the viewer closed it (an unknown id is fine too)

The offer answers 409 when the PC is not connected, has no video support or already sends its streams, 504 when the
agent never answers and 502 with the agent's reason when it could not answer.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from automaton_manager.server import ServerContext
from automaton_manager.server.access.AuthGate import SESSION_COOKIE
from automaton_manager.server.clients.AgentLinks import ClientOffline
from automaton_manager.server.media.IceServers import IceServers
from automaton_manager.server.media.VideoStreams import AgentFailed, Offer, VideoRefused

router = APIRouter()


class OfferBody(BaseModel):
    sdp: str
    type: str = "offer"
    automaton: str = ""
    fps: int = 30
    maxWidth: int = 960
    maxBitrate: int = 8_000_000


def _IceServers(context: ServerContext.ServerContext) -> list[dict]:
    return IceServers(context.config.turnHost, context.config.turnSecret)


@router.get("/api/video/ice_servers")
def VideoIceServers(request: Request) -> dict:
    return {"iceServers": _IceServers(ServerContext.FromRequest(request))}


@router.post("/api/clients/{clientId}/video/offer")
async def VideoOffer(clientId: str, body: OfferBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    iceServers = _IceServers(context)
    offer = Offer(body.sdp, body.type, body.automaton, body.fps, body.maxWidth, body.maxBitrate)
    try:
        streamId, answer = await context.video.Open(clientId, request.cookies.get(SESSION_COOKIE, ""), offer,
                                                     iceServers)
    except (VideoRefused, ClientOffline) as error:
        detail = str(error) if isinstance(error, VideoRefused) else "client not connected"
        raise HTTPException(409, detail) from error
    except TimeoutError as error:
        raise HTTPException(504, "client did not answer the video offer") from error
    except AgentFailed as error:
        raise HTTPException(502, str(error)) from error
    # echoed so the browser's peer connection uses the same TURN as the agent's
    return {"streamId": streamId, **answer, "iceServers": iceServers}


@router.delete("/api/clients/{clientId}/video/{streamId}")
async def CloseVideo(clientId: str, streamId: str, request: Request) -> dict:
    await ServerContext.FromRequest(request).video.Close(clientId, streamId)
    return {"ok": True}

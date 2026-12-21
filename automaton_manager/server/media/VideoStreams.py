"""The video streams the dashboard has open, each bound to the login session that opened it.

The server never carries media: it relays a browser's WebRTC offer to the agent (VIDEO_OFFER) and the answer back,
then only keeps the book. A stream ends (VIDEO_STOP to its agent) when its viewer closes it, when the session that
opened it is logged out, revoked or expired, or when its agent leaves. Desktop Duplication allows four captures per
PC, shared with Sunshine, Discord, the NVIDIA overlay and the like, so a PC sends at most MAX_STREAMS_PER_PC."""

from __future__ import annotations

import asyncio
import logging
import secrets
from collections.abc import Callable
from dataclasses import dataclass

from automaton_manager.server.clients.AgentLinks import AgentLinks
from automaton_manager.shared import WireProtocol

MAX_STREAMS_PER_PC = 2
OFFER_TIMEOUT_SECONDS = 15
# how often the sessions behind the open streams are checked
SESSION_CHECK_SECONDS = 10
MAX_FPS = 90
# Ultra's bitrate ceiling range, above aiortc's own floors
MIN_BITRATE = 1_000_000
MAX_BITRATE = 100_000_000

log = logging.getLogger("automaton_manager.server")


class VideoRefused(Exception):
    """The offer cannot go to this PC; the message is shown to the viewer."""


class AgentFailed(Exception):
    """The agent answered the offer with an error."""


@dataclass(frozen=True)
class Stream:
    streamId: str
    clientId: str
    sessionToken: str


@dataclass(frozen=True)
class Offer:
    sdp: str
    type: str
    automaton: str
    fps: int
    maxWidth: int
    maxBitrate: int


def _Clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


class VideoStreams:
    def __init__(self, links: AgentLinks, sessionIsLive: Callable[[str], bool]) -> None:
        self._links = links
        self._sessionIsLive = sessionIsLive
        self._streams: dict[str, Stream] = {}
        self._videoAgents: set[str] = set()

    def AgentJoined(self, clientId: str, features: list) -> None:
        """A new link starts with no streams: the agent ended those of its previous link when it dropped."""
        self._DropStreamsOf(clientId)
        if WireProtocol.FEATURE_VIDEO in features:
            self._videoAgents.add(clientId)
        else:
            self._videoAgents.discard(clientId)

    def AgentLeft(self, clientId: str) -> None:
        """The agent ends its streams itself when the link drops; only the book is cleared here."""
        self._videoAgents.discard(clientId)
        self._DropStreamsOf(clientId)

    def _DropStreamsOf(self, clientId: str) -> None:
        for stream in self._StreamsOf(clientId):
            del self._streams[stream.streamId]

    def Ended(self, streamId: str, reason: str) -> None:
        stream = self._streams.pop(streamId, None)
        if stream is not None:
            log.info("video stream %s from %s ended: %s", streamId, stream.clientId, reason)

    def OpenCount(self) -> int:
        return len(self._streams)

    def _StreamsOf(self, clientId: str) -> list[Stream]:
        return [stream for stream in self._streams.values() if stream.clientId == clientId]

    async def Open(self, clientId: str, sessionToken: str, offer: Offer, iceServers: list[dict]) -> tuple[str, dict]:
        """(stream id, the agent's {sdp, type}). Raises VideoRefused, ClientOffline, TimeoutError or AgentFailed."""
        if not self._links.IsConnected(clientId):
            raise VideoRefused("client not connected")
        if clientId not in self._videoAgents:
            raise VideoRefused("this PC's agent has no video support")
        if len(self._StreamsOf(clientId)) >= MAX_STREAMS_PER_PC:
            raise VideoRefused(f"this PC already sends {MAX_STREAMS_PER_PC} video streams")
        streamId = secrets.token_hex(8)
        stream = Stream(streamId, clientId, sessionToken)
        # booked before the answer arrives, so two offers at once cannot both pass the limit
        self._streams[streamId] = stream
        request = {"streamId": streamId, "sdp": offer.sdp, "type": offer.type, "automaton": offer.automaton,
                   "fps": _Clamp(offer.fps, 1, MAX_FPS), "maxWidth": offer.maxWidth,
                   "maxBitrate": _Clamp(offer.maxBitrate, MIN_BITRATE, MAX_BITRATE), "iceServers": iceServers}
        try:
            answer = await self._links.Request(clientId, WireProtocol.VIDEO_OFFER, request, OFFER_TIMEOUT_SECONDS)
        except BaseException:
            self._streams.pop(streamId, None)
            raise
        if answer.get("error"):
            self._streams.pop(streamId, None)
            raise AgentFailed(str(answer["error"]))
        log.info("video stream %s from %s opened (%s)", streamId, clientId, offer.automaton)
        return streamId, {"sdp": answer.get("sdp"), "type": answer.get("type", "answer")}

    async def Close(self, clientId: str, streamId: str) -> None:
        stream = self._streams.get(streamId)
        if (stream is None) or (stream.clientId != clientId):
            return
        del self._streams[streamId]
        await self._links.Tell(clientId, WireProtocol.VIDEO_STOP, {"streamId": streamId})

    async def CloseDeadSessions(self) -> None:
        dead = [stream for stream in self._streams.values() if not self._sessionIsLive(stream.sessionToken)]
        for stream in dead:
            log.info("video stream %s from %s: its login session ended", stream.streamId, stream.clientId)
            await self.Close(stream.clientId, stream.streamId)


async def RunSessionChecks(streams: VideoStreams, intervalSeconds: float = SESSION_CHECK_SECONDS) -> None:
    while True:
        await asyncio.sleep(intervalSeconds)
        try:
            await streams.CloseDeadSessions()
        except Exception:
            log.exception("video session check failed")

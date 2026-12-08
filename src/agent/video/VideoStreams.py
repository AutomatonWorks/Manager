"""This PC's live video streams, by stream id: the agent's side of WireProtocol.VIDEO_OFFER, VIDEO_STOP and
VIDEO_ENDED. One stream is one WebRTC call straight to the viewer's browser plus its capture threads (picture, sound).

aiortc and av are heavy (av bundles native codec libraries): this module only checks they are installed, and the
modules that use them are imported once an offer arrives.
"""

from __future__ import annotations

import asyncio
import importlib.util
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from automaton_manager.shared import WireProtocol

# the server enforces it too; Desktop Duplication allows 4 sessions per PC, shared with other apps
MAX_STREAMS = 2
TOO_MANY_STREAMS = f"this PC already sends {MAX_STREAMS} video streams"
NO_VIDEO_SUPPORT = "this PC's agent has no video support"
ENDING_STATES = ("failed", "closed", "disconnected")

log = logging.getLogger("automaton_manager.agent")

# (verb, data, request id) to the manager
Send = Callable[[str, dict, Any], Awaitable[None]]


def VideoSupported() -> bool:
    return (importlib.util.find_spec("aiortc") is not None) and (importlib.util.find_spec("av") is not None)


def Features() -> list[str]:
    """What HELLO lists in "features"."""
    return [WireProtocol.FEATURE_VIDEO] if VideoSupported() else []


class VideoStreams:
    """One per manager session: CloseAll ends every stream and every offer still being answered."""

    def __init__(self, send: Send, gameImages: Callable[[str], tuple[str, ...]]) -> None:
        """`gameImages(automatonId)`: the exe names of the games the stream may show; that automaton's game, or
        every automaton's game for "" (blocking)."""
        self._send = send
        self._gameImages = gameImages
        # streamId -> (peer connection, video track, audio track)
        self._streams: dict[str, tuple] = {}
        self._starting: set[str] = set()
        self._tasks: set[asyncio.Task] = set()

    def StartOffer(self, offer: Any, requestId: Any) -> None:
        self._Track(self._AnswerOffer(offer, requestId))

    def StartStop(self, data: Any) -> None:
        streamId = data.get("streamId") if isinstance(data, dict) else None
        if isinstance(streamId, str):
            self._Track(self._Close(streamId))

    def Count(self) -> int:
        return len(self._streams)

    def Peer(self, streamId: str):
        """The stream's RTCPeerConnection, None when it is not live."""
        stream = self._streams.get(streamId)
        return None if (stream is None) else stream[0]

    async def CloseAll(self) -> None:
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for streamId in list(self._streams):
            await self._Close(streamId)

    async def Offer(self, offer: Any) -> dict:
        """The VIDEO_ANSWER data: {sdp, type} or {error}."""
        if not VideoSupported():
            return {"error": NO_VIDEO_SUPPORT}
        if (not isinstance(offer, dict)) or (not isinstance(offer.get("streamId"), str)):
            return {"error": "not a video offer"}
        if (len(self._streams) + len(self._starting)) >= MAX_STREAMS:
            return {"error": TOO_MANY_STREAMS}
        streamId = offer["streamId"]
        try:
            return await self._Answer(streamId, offer)
        except Exception as error:
            log.error("could not answer a video offer: %s", error)
            await self._Close(streamId)
            return {"error": f"the client could not answer the offer: {error}"}

    async def _Answer(self, streamId: str, offer: dict) -> dict:
        from automaton_manager.agent.video import StreamSettings, VideoPeer
        from automaton_manager.agent.video.EncodedTrack import EncodedTrack
        from automaton_manager.agent.video.LoopbackTrack import LoopbackCapture, LoopbackTrack

        settings = StreamSettings.FromOffer(offer)
        # counted from now on: a third offer arriving meanwhile is refused
        self._starting.add(streamId)
        try:
            images = await asyncio.to_thread(self._gameImages, str(offer.get("automaton") or ""))
        finally:
            self._starting.discard(streamId)
        peer = VideoPeer.NewPeer(offer.get("iceServers"))
        track = EncodedTrack(images, settings, lambda reason: self._Ended(streamId, reason))
        audio = LoopbackTrack(LoopbackCapture())
        self._streams[streamId] = (peer, track, audio)

        @peer.on("connectionstatechange")
        def StateChanged() -> None:
            if peer.connectionState in ENDING_STATES:
                self._Ended(streamId, f"peer connection {peer.connectionState}")

        answer = await VideoPeer.Answer(peer, track, audio, str(offer.get("sdp") or ""), str(offer.get("type") or "offer"))
        log.info("video stream %s of %r started", streamId, offer.get("automaton"))
        return answer

    async def _AnswerOffer(self, offer: Any, requestId: Any) -> None:
        await self._send(WireProtocol.VIDEO_ANSWER, await self.Offer(offer), requestId)

    def _Ended(self, streamId: str, reason: str) -> None:
        """A stream ending on its own; one already closed (a VIDEO_STOP, the session's end) is not reported."""
        if streamId in self._streams:
            self._Track(self._EndAndReport(streamId, reason))

    async def _EndAndReport(self, streamId: str, reason: str) -> None:
        if streamId not in self._streams:
            return
        await self._Close(streamId)
        log.info("video stream %s ended: %s", streamId, reason)
        await self._send(WireProtocol.VIDEO_ENDED, {"streamId": streamId, "reason": reason}, None)

    async def _Close(self, streamId: str) -> None:
        """Stops the track (and its capture) too: aiortc only stops a track once media has flowed, and a call that
        never connected would keep its capture running."""
        stream = self._streams.pop(streamId, None)
        if stream is None:
            return
        peer, track, audio = stream
        track.stop()
        audio.stop()
        await peer.close()

    def _Track(self, job: Awaitable[None]) -> None:
        task = asyncio.ensure_future(job)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

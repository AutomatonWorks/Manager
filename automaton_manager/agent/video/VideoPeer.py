"""The agent's side of one WebRTC call (Ultra's mixins/webrtc.py): it answers the viewer's offer with the encoded
video track and the PC's sound. Non-trickle ICE: the answer waits for the candidates to be gathered into its SDP, the
manager only relays it."""

from __future__ import annotations

import asyncio
import contextlib

from aiortc import RTCConfiguration, RTCIceServer, RTCPeerConnection, RTCRtpSender, RTCSessionDescription

from automaton_manager.agent.video.EncodedTrack import EncodedTrack
from automaton_manager.agent.video.LoopbackTrack import LoopbackTrack

ICE_GATHER_SECONDS = 5.0


def NewPeer(iceServers: list | None) -> RTCPeerConnection:
    """`iceServers` as the offer carries them: [{urls, username?, credential?}], empty on a LAN. Always an explicit
    list: with no configuration aiortc asks Google's STUN server, and gathering then waits on it where UDP is slow."""
    servers = [RTCIceServer(**server) for server in (iceServers or [])]
    return RTCPeerConnection(RTCConfiguration(iceServers=servers))


def _H264Only() -> list:
    """The packets are H.264 already: VP8 must not be negotiated. RTX stays for retransmissions."""
    codecs = RTCRtpSender.getCapabilities("video").codecs
    return [codec for codec in codecs if codec.mimeType.lower() in ("video/h264", "video/rtx")]


def _OpusOnly() -> list:
    """PCMU and PCMA are 8 kHz telephone sound."""
    return [codec for codec in RTCRtpSender.getCapabilities("audio").codecs if codec.mimeType.lower() == "audio/opus"]


def _OffersAudio(sdp: str) -> bool:
    return any(line.startswith("m=audio") for line in sdp.splitlines())


def _WireKeyframes(sender: RTCRtpSender, track: EncodedTrack) -> None:
    """aiortc answers the viewer's PLI or FIR through the sender's _send_keyframe, which only flags its own encoder,
    unused here: the request is passed on to the capture's encoder too."""
    original = sender._send_keyframe

    def SendKeyframe() -> None:
        track.RequestKeyframe()
        original()

    sender._send_keyframe = SendKeyframe


async def Answer(peer: RTCPeerConnection, track: EncodedTrack, audio: LoopbackTrack, sdp: str, kind: str) -> dict:
    """{sdp, type} of the answer, with every ICE candidate gathered in the time allowed."""
    # the transceivers exist before the offer is read, so the offer's video and audio sections take them and their
    # codecs. Audio only when the offer asks for it (a player from before it does not): aiortc cannot answer with a
    # transceiver no section took.
    transceiver = peer.addTransceiver(track, direction="sendonly")
    transceiver.setCodecPreferences(_H264Only())
    _WireKeyframes(transceiver.sender, track)
    if _OffersAudio(sdp):
        peer.addTransceiver(audio, direction="sendonly").setCodecPreferences(_OpusOnly())
    await peer.setRemoteDescription(RTCSessionDescription(sdp, kind))
    await peer.setLocalDescription(await peer.createAnswer())
    await _WaitIceComplete(peer)
    return {"sdp": peer.localDescription.sdp, "type": peer.localDescription.type}


async def _WaitIceComplete(peer: RTCPeerConnection) -> None:
    if peer.iceGatheringState == "complete":
        return
    done = asyncio.Event()

    @peer.on("icegatheringstatechange")
    def Changed() -> None:
        if peer.iceGatheringState == "complete":
            done.set()

    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(done.wait(), ICE_GATHER_SECONDS)

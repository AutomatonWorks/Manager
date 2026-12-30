"""Video streams end to end on loopback: a real aiortc peer plays the viewer's browser (a recvonly video offer) and the
agent answers it, sending the placeholder card (no automaton has a game window here: no screen is captured)."""

from __future__ import annotations

import asyncio
import threading
import time

import pytest
from aiortc import RTCPeerConnection, RTCSessionDescription
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN
from websockets.asyncio.server import serve

from automaton_manager.agent.Agent import Agent
from automaton_manager.agent.video import PlaceholderCard, VideoPeer
from automaton_manager.agent.video import VideoEncoder as VideoEncoderModule
from automaton_manager.agent.video.VideoStreams import MAX_STREAMS, TOO_MANY_STREAMS, VideoStreams
from automaton_manager.shared import WireProtocol

WAIT_SECONDS = 5
# the whole start through the agent: connect, both peers' ICE gathering, the first frame
START_SECONDS = 20


class Manager:
    """What the agent sends the manager, in order."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, dict, object]] = []

    async def Send(self, verb: str, data: dict, requestId) -> None:
        self.sent.append((verb, data, requestId))


async def _Viewer(audio: bool = False) -> RTCPeerConnection:
    viewer = VideoPeer.NewPeer([])
    viewer.addTransceiver("video", direction="recvonly")
    if audio:
        viewer.addTransceiver("audio", direction="recvonly")
    await viewer.setLocalDescription(await viewer.createOffer())
    return viewer


def _Offer(viewer: RTCPeerConnection, streamId: str) -> dict:
    return {"streamId": streamId, "sdp": viewer.localDescription.sdp, "type": viewer.localDescription.type,
            "automaton": "FakeAutomaton", "fps": 30, "maxWidth": 640, "maxBitrate": 1_500_000, "iceServers": []}


async def _FirstFrame(viewer: RTCPeerConnection, answer: dict):
    arrived = asyncio.get_running_loop().create_future()
    viewer.on("track", arrived.set_result)
    await viewer.setRemoteDescription(RTCSessionDescription(answer["sdp"], answer["type"]))
    track = await asyncio.wait_for(arrived, START_SECONDS)
    return await asyncio.wait_for(track.recv(), START_SECONDS)


def _CaptureThreads() -> int:
    return sum(1 for thread in threading.enumerate() if thread.name == "video-capture")


async def _NoCaptureLeft() -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    while _CaptureThreads() > 0:
        assert time.monotonic() < deadline, "a capture thread outlived its stream"
        await asyncio.sleep(0.05)


def _Streams(manager: Manager) -> VideoStreams:
    return VideoStreams(manager.Send, lambda automatonId: ())


def test_AViewerGetsThePlaceholderCard():
    async def Scenario():
        streams = _Streams(Manager())
        viewer = await _Viewer()
        answer = await streams.Offer(_Offer(viewer, "s1"))
        assert answer["type"] == "answer"
        assert "H264" in answer["sdp"]
        frame = await _FirstFrame(viewer, answer)
        await viewer.close()
        await streams.CloseAll()
        return frame

    frame = asyncio.run(Scenario())
    assert (frame.width, frame.height) == (PlaceholderCard.WIDTH, PlaceholderCard.HEIGHT)
    corner = bytes(frame.reformat(format="rgb24").planes[0])[:3]
    assert all(abs(got - wanted) < 12 for got, wanted in zip(corner, PlaceholderCard.BACKGROUND, strict=True))


def test_AViewerThatAsksForSoundGetsAnOpusTrack():
    async def Scenario():
        streams = _Streams(Manager())
        viewer = await _Viewer(audio=True)
        answer = await streams.Offer(_Offer(viewer, "s1"))
        tracks: dict[str, asyncio.Future] = {kind: asyncio.get_running_loop().create_future() for kind in ("video", "audio")}
        viewer.on("track", lambda track: tracks[track.kind].set_result(track))
        await viewer.setRemoteDescription(RTCSessionDescription(answer["sdp"], answer["type"]))
        audio = await asyncio.wait_for(tracks["audio"], START_SECONDS)
        frame = await asyncio.wait_for(audio.recv(), START_SECONDS)
        await viewer.close()
        await streams.CloseAll()
        return answer["sdp"], frame

    sdp, frame = asyncio.run(Scenario())
    assert "opus" in sdp.lower()
    assert "pcmu" not in sdp.lower()
    assert frame.sample_rate == 48_000


def test_StoppingAStreamClosesItsCallAndCapture():
    async def Scenario():
        manager = Manager()
        streams = _Streams(manager)
        viewer = await _Viewer()
        await _FirstFrame(viewer, await streams.Offer(_Offer(viewer, "s1")))
        peer = streams.Peer("s1")
        streams.StartStop({"streamId": "s1"})
        await _NoCaptureLeft()
        await viewer.close()
        await streams.CloseAll()
        return peer.connectionState, streams.Count(), manager.sent

    state, count, sent = asyncio.run(Scenario())
    assert state == "closed"
    assert count == 0
    # a stop asked for is no ending to report
    assert sent == []


def test_AViewerThatLeavesEndsItsStream():
    async def Scenario():
        manager = Manager()
        streams = _Streams(manager)
        viewer = await _Viewer()
        await _FirstFrame(viewer, await streams.Offer(_Offer(viewer, "s1")))
        await viewer.close()
        deadline = time.monotonic() + 15
        while not manager.sent:
            assert time.monotonic() < deadline, "the agent never noticed the viewer left"
            await asyncio.sleep(0.1)
        await _NoCaptureLeft()
        await streams.CloseAll()
        return manager.sent

    [(verb, data, requestId)] = asyncio.run(Scenario())
    assert (verb, data["streamId"], requestId) == (WireProtocol.VIDEO_ENDED, "s1", None)
    assert data["reason"].startswith("peer connection")


def test_AThirdStreamIsRefused():
    async def Scenario():
        streams = _Streams(Manager())
        viewers = [await _Viewer() for _ in range(MAX_STREAMS + 1)]
        answers = [await streams.Offer(_Offer(viewer, f"s{index}")) for index, viewer in enumerate(viewers)]
        count = streams.Count()
        for viewer in viewers:
            await viewer.close()
        await streams.CloseAll()
        await _NoCaptureLeft()
        return answers, count

    answers, count = asyncio.run(Scenario())
    assert [("error" in answer) for answer in answers] == [False, False, True]
    assert answers[-1]["error"] == TOO_MANY_STREAMS
    assert count == MAX_STREAMS


def test_AKeyframeRequestReachesTheEncoder(monkeypatch):
    asked: list[bool] = []
    encode = VideoEncoderModule.VideoEncoder.Encode

    def Recording(self, frame, keyframe):
        asked.append(keyframe)
        return encode(self, frame, keyframe)

    monkeypatch.setattr(VideoEncoderModule.VideoEncoder, "Encode", Recording)

    async def Scenario():
        streams = _Streams(Manager())
        viewer = await _Viewer()
        await _FirstFrame(viewer, await streams.Offer(_Offer(viewer, "s1")))
        # what aiortc calls when the viewer sends a PLI or a FIR
        [sender] = streams.Peer("s1").getSenders()
        sender._send_keyframe()
        deadline = time.monotonic() + WAIT_SECONDS
        while True not in asked:
            assert time.monotonic() < deadline, "the keyframe request never reached the encoder"
            await asyncio.sleep(0.02)
        await viewer.close()
        await streams.CloseAll()

    asyncio.run(Scenario())


def test_ABadOfferGetsAnErrorAndLeavesNothingRunning():
    async def Scenario():
        streams = _Streams(Manager())
        answer = await streams.Offer({"streamId": "s1", "sdp": "not an sdp", "type": "offer"})
        await _NoCaptureLeft()
        return answer, streams.Count()

    answer, count = asyncio.run(Scenario())
    assert "error" in answer
    assert count == 0


@pytest.mark.parametrize("offer", [None, {"sdp": "v=0"}, {"streamId": "s1", "fps": "fast"}])
def test_AMalformedOfferIsRefused(offer):
    answer = asyncio.run(_Streams(Manager()).Offer(offer))
    assert "error" in answer
    assert _CaptureThreads() == 0


def test_TheLinkDroppingEndsEveryStream():
    """Through the agent itself: a fake manager says welcome, relays an offer, reads the answer and hangs up."""
    seen: dict = {}

    async def FakeManager(socket) -> None:
        seen["hello"] = WireProtocol.Decode(await socket.recv())
        await socket.send(WireProtocol.Encode(WireProtocol.WELCOME, {"protocol": WireProtocol.PROTOCOL_VERSION}))
        viewer = await _Viewer()
        await socket.send(WireProtocol.Encode(WireProtocol.VIDEO_OFFER, _Offer(viewer, "s1"), 7))
        seen["answer"] = WireProtocol.Decode(await socket.recv())
        seen["frame"] = await _FirstFrame(viewer, seen["answer"].data)
        seen["captures"] = _CaptureThreads()
        await viewer.close()

    async def Scenario():
        async with serve(FakeManager, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            agent = Agent(f"ws://127.0.0.1:{port}", FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME)
            task = asyncio.create_task(agent.Run())
            deadline = time.monotonic() + START_SECONDS
            while "captures" not in seen:
                assert time.monotonic() < deadline, "the stream never started"
                await asyncio.sleep(0.05)
            await _NoCaptureLeft()
            task.cancel()

    asyncio.run(Scenario())
    assert seen["hello"].data["features"] == [WireProtocol.FEATURE_VIDEO, WireProtocol.FEATURE_RUN_REPORT]
    assert (seen["answer"].verb, seen["answer"].requestId) == (WireProtocol.VIDEO_ANSWER, 7)
    assert seen["captures"] == 1

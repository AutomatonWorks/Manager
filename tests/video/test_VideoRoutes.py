import asyncio
import contextlib
import threading
import time

import httpx
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN
from websockets.asyncio.client import connect

from automaton_manager.server.media import VideoStreams
from automaton_manager.server.media.IceServers import TURN_PORT
from automaton_manager.shared import WireProtocol

OFFER = {"sdp": "v=0 offer", "type": "offer", "automaton": "ZZZ-Automaton", "fps": 30, "maxWidth": 960,
         "maxBitrate": 8_000_000}


class FakeVideoAgent:
    """An agent that speaks only the video verbs: answers every offer with `reply` (None: never answers) and records
    what the manager sent it."""

    def __init__(self, url: str, features: list[str], reply: dict | None) -> None:
        self.url = url
        self.features = features
        self.reply = reply
        self.received: list[WireProtocol.Message] = []
        self.ready = threading.Event()
        self._loop = asyncio.new_event_loop()
        self._task = None
        self._socket = None
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)

    def Start(self) -> None:
        self._thread.start()

        async def Spawn():
            return asyncio.create_task(self._Run())

        self._task = asyncio.run_coroutine_threadsafe(Spawn(), self._loop).result(5)
        assert self.ready.wait(5), "the fake agent never got its welcome"

    async def _Run(self) -> None:
        async with connect(self.url, additional_headers={"Authorization": f"Bearer {FAKE_TOKEN}"}) as socket:
            self._socket = socket
            hello = {"protocol": WireProtocol.PROTOCOL_VERSION, "clientId": FAKE_CLIENT_ID, "name": FAKE_CLIENT_NAME,
                     "version": "0.0.1", "features": self.features}
            await socket.send(WireProtocol.Encode(WireProtocol.HELLO, hello))
            await socket.recv()
            self.ready.set()
            async for raw in socket:
                message = WireProtocol.Decode(raw)
                self.received.append(message)
                if (message.verb == WireProtocol.VIDEO_OFFER) and (self.reply is not None):
                    await socket.send(WireProtocol.Encode(WireProtocol.VIDEO_ANSWER, self.reply, message.requestId))

    def Send(self, verb: str, data: dict) -> None:
        asyncio.run_coroutine_threadsafe(self._socket.send(WireProtocol.Encode(verb, data)), self._loop).result(5)

    def Stop(self) -> None:
        async def Cancel():
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

        asyncio.run_coroutine_threadsafe(Cancel(), self._loop).result(5)
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(5)
        self._loop.close()

    def Verbs(self) -> list[str]:
        return [message.verb for message in self.received]


@contextlib.contextmanager
def _Agent(liveServer, features=(WireProtocol.FEATURE_VIDEO,), reply=None):
    agent = FakeVideoAgent(liveServer.agentUrl, list(features), reply or {"sdp": "v=0 answer", "type": "answer"})
    agent.Start()
    try:
        yield agent
    finally:
        agent.Stop()


def _WaitFor(condition, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "condition never became true"
        time.sleep(0.05)


def _Offer(liveServer, http=None):
    return (http or liveServer.http).post(f"/api/clients/{FAKE_CLIENT_ID}/video/offer", json=OFFER, timeout=20)


def test_TheOfferReachesTheAgentAndTheAnswerTheBrowser(liveServer):
    with _Agent(liveServer) as agent:
        reply = _Offer(liveServer)
        assert reply.status_code == 200
        body = reply.json()
        assert (body["sdp"], body["type"], body["iceServers"]) == ("v=0 answer", "answer", [])
        [offer] = agent.received
        assert offer.verb == WireProtocol.VIDEO_OFFER
        assert offer.data == {**OFFER, "streamId": body["streamId"], "iceServers": []}


def test_ClosingTheStreamTellsTheAgentToStop(liveServer):
    with _Agent(liveServer) as agent:
        streamId = _Offer(liveServer).json()["streamId"]
        closed = liveServer.http.delete(f"/api/clients/{FAKE_CLIENT_ID}/video/{streamId}")
        assert closed.json() == {"ok": True}
        _WaitFor(lambda: WireProtocol.VIDEO_STOP in agent.Verbs())
        assert agent.received[-1].data == {"streamId": streamId}


def test_NobodyLoggedOutCanOpenAStreamOrGetTheIceServers(liveServer):
    with _Agent(liveServer) as agent, httpx.Client(base_url=liveServer.baseUrl) as stranger:
        assert _Offer(liveServer, stranger).status_code == 401
        assert stranger.get("/api/video/ice_servers").status_code == 401
        assert agent.received == []


def test_AnOfflinePcOrOneWithoutVideoIsA409(liveServer):
    assert _Offer(liveServer).json() == {"detail": "client not connected"}
    with _Agent(liveServer, features=()):
        reply = _Offer(liveServer)
        assert (reply.status_code, reply.json()["detail"]) == (409, "this PC's agent has no video support")


def test_AThirdStreamFromOnePcIsA409(liveServer):
    with _Agent(liveServer):
        assert [_Offer(liveServer).status_code for _ in range(3)] == [200, 200, 409]


def test_AnAgentErrorIsA502WithItsReason(liveServer):
    with _Agent(liveServer, reply={"error": "the client could not answer the offer: no encoder"}):
        reply = _Offer(liveServer)
        assert (reply.status_code, reply.json()["detail"]) == (502, "the client could not answer the offer: no encoder")


def test_AnAgentThatNeverAnswersIsA504(liveServer, monkeypatch):
    monkeypatch.setattr(VideoStreams, "OFFER_TIMEOUT_SECONDS", 0.5)
    with _Agent(liveServer) as agent:
        agent.reply = None
        reply = _Offer(liveServer)
        assert (reply.status_code, reply.json()["detail"]) == (504, "client did not answer the video offer")


def test_ATurnHostInServerJsonIsHandedToBothPeers(liveServer, serverConfig):
    serverConfig.turnHost = "turn.example.test"
    serverConfig.turnSecret = "test-turn-secret"
    with _Agent(liveServer) as agent:
        iceServers = liveServer.http.get("/api/video/ice_servers").json()["iceServers"]
        assert iceServers[0] == {"urls": f"stun:turn.example.test:{TURN_PORT}"}
        assert _Offer(liveServer).json()["iceServers"][1]["urls"][0].startswith("turn:turn.example.test")
        assert agent.received[0].data["iceServers"][1]["username"] != ""


def test_AStreamTheAgentEndsLeavesRoomForAnother(liveServer):
    with _Agent(liveServer) as agent:
        streamIds = [_Offer(liveServer).json()["streamId"] for _ in range(2)]
        assert _Offer(liveServer).status_code == 409
        agent.Send(WireProtocol.VIDEO_ENDED, {"streamId": streamIds[0], "reason": "the viewer went away"})
        _WaitFor(lambda: _Offer(liveServer).status_code == 200)

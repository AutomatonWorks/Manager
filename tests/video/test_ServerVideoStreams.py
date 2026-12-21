import asyncio

import pytest

from automaton_manager.server.clients.AgentLinks import ClientOffline
from automaton_manager.server.media.IceServers import TURN_PORT, IceServers, TurnCredentials
from automaton_manager.server.media.VideoStreams import (
    MAX_STREAMS_PER_PC,
    AgentFailed,
    Offer,
    VideoRefused,
    VideoStreams,
)
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.shared import WireProtocol

PC = "pc-1"
OTHER_PC = "pc-2"
OFFER = Offer(sdp="v=0 offer", type="offer", automaton="ZZZ-Automaton", fps=60, maxWidth=1280, maxBitrate=8_000_000)


class FakeLinks:
    """The agents' sockets: answers each VIDEO_OFFER with `reply` (or raises it) and records every message."""

    def __init__(self, connected=(PC, OTHER_PC)) -> None:
        self.connected = set(connected)
        self.requests: list[tuple[str, str, dict]] = []
        self.told: list[tuple[str, str, dict]] = []
        self.reply: dict | BaseException = {"sdp": "v=0 answer", "type": "answer"}

    def IsConnected(self, clientId: str) -> bool:
        return clientId in self.connected

    async def Request(self, clientId: str, verb: str, data: dict, timeoutSeconds: float) -> dict:
        self.requests.append((clientId, verb, data))
        if isinstance(self.reply, BaseException):
            raise self.reply
        return self.reply

    async def Tell(self, clientId: str, verb: str, data: dict) -> None:
        self.told.append((clientId, verb, data))


def _Streams(links: FakeLinks, liveSessions=("session-a", "session-b")) -> VideoStreams:
    streams = VideoStreams(links, lambda token: token in liveSessions)
    for clientId in links.connected:
        streams.AgentJoined(clientId, [WireProtocol.FEATURE_VIDEO])
    return streams


def _Open(streams: VideoStreams, clientId: str = PC, session: str = "session-a", offer: Offer = OFFER):
    return asyncio.run(streams.Open(clientId, session, offer, []))


def test_AnOfferGoesToTheAgentAndItsAnswerComesBackWithAStreamId():
    links = FakeLinks()
    streamId, answer = _Open(_Streams(links))
    assert answer == {"sdp": "v=0 answer", "type": "answer"}
    [(clientId, verb, sent)] = links.requests
    assert (clientId, verb) == (PC, WireProtocol.VIDEO_OFFER)
    assert sent == {"streamId": streamId, "sdp": "v=0 offer", "type": "offer", "automaton": "ZZZ-Automaton",
                    "fps": 60, "maxWidth": 1280, "maxBitrate": 8_000_000, "iceServers": []}


def test_FpsAndBitrateAreKeptToUltrasRanges():
    links = FakeLinks()
    _Open(_Streams(links), offer=Offer("v=0", "offer", "a", fps=500, maxWidth=640, maxBitrate=1))
    sent = links.requests[0][2]
    assert (sent["fps"], sent["maxBitrate"]) == (90, 1_000_000)


@pytest.mark.parametrize(("links", "features", "reason"), [
    (FakeLinks(connected=()), [WireProtocol.FEATURE_VIDEO], "client not connected"),
    (FakeLinks(), [], "this PC's agent has no video support"),
])
def test_AnOfferIsRefusedWhenThePcCannotSendVideo(links, features, reason):
    streams = VideoStreams(links, lambda token: True)
    streams.AgentJoined(PC, features)
    with pytest.raises(VideoRefused, match=reason):
        _Open(streams)
    assert links.requests == []


def test_APcSendsAtMostTwoStreamsAndClosingOneMakesRoom():
    links = FakeLinks()
    streams = _Streams(links)
    opened = [_Open(streams)[0] for _ in range(MAX_STREAMS_PER_PC)]
    with pytest.raises(VideoRefused, match="already sends 2 video streams"):
        _Open(streams)
    _Open(streams, clientId=OTHER_PC)
    asyncio.run(streams.Close(PC, opened[0]))
    _Open(streams)


@pytest.mark.parametrize("failure", [TimeoutError(), ClientOffline(PC), {"error": "no window"}])
def test_AFailedOfferLeavesNoStreamBehind(failure):
    links = FakeLinks()
    links.reply = failure
    streams = _Streams(links)
    with pytest.raises((TimeoutError, ClientOffline, AgentFailed)):
        _Open(streams)
    assert streams.OpenCount() == 0


def test_AnAgentErrorIsReportedWithItsReason():
    links = FakeLinks()
    links.reply = {"error": "this PC already sends 2 video streams"}
    with pytest.raises(AgentFailed, match="already sends 2"):
        _Open(_Streams(links))


def test_ClosingAStreamTellsItsAgentToStop():
    links = FakeLinks()
    streams = _Streams(links)
    streamId, _answer = _Open(streams)
    asyncio.run(streams.Close(OTHER_PC, streamId))
    asyncio.run(streams.Close(PC, "unknown"))
    assert links.told == []
    asyncio.run(streams.Close(PC, streamId))
    assert links.told == [(PC, WireProtocol.VIDEO_STOP, {"streamId": streamId})]
    assert streams.OpenCount() == 0


def test_AStreamEndsWhenTheSessionThatOpenedItEnds():
    links = FakeLinks()
    live = {"session-a", "session-b"}
    streams = VideoStreams(links, lambda token: token in live)
    streams.AgentJoined(PC, [WireProtocol.FEATURE_VIDEO])
    loggedOut, _answer = _Open(streams, session="session-a")
    kept, _answer = _Open(streams, session="session-b")
    live.discard("session-a")
    asyncio.run(streams.CloseDeadSessions())
    assert links.told == [(PC, WireProtocol.VIDEO_STOP, {"streamId": loggedOut})]
    assert streams.OpenCount() == 1
    asyncio.run(streams.Close(PC, kept))


def test_AnAgentLeavingOrReconnectingClearsItsStreams():
    links = FakeLinks()
    streams = _Streams(links)
    _Open(streams)
    streams.AgentJoined(PC, [WireProtocol.FEATURE_VIDEO])
    assert streams.OpenCount() == 0
    _Open(streams)
    streams.AgentLeft(PC)
    assert streams.OpenCount() == 0
    with pytest.raises(VideoRefused, match="no video support"):
        _Open(streams)


def test_AStreamTheAgentEndedLeavesTheBook():
    streams = _Streams(FakeLinks())
    streamId, _answer = _Open(streams)
    streams.Ended(streamId, "the viewer went away")
    assert streams.OpenCount() == 0


def test_NoTurnHostMeansLanOnly():
    assert IceServers("", "secret") == []


def test_TheTurnSecretIsGeneratedOnceAndKept(tmp_path):
    first = ServerConfig.Load(tmp_path).turnSecret
    assert len(first) >= 32
    assert ServerConfig.Load(tmp_path).turnSecret == first


def test_AConfiguredCoturnIsHandedOutWithTimeLimitedCredentials():
    stun, turn = IceServers("turn.example.test", "secret", clock=lambda: 1000)
    assert stun == {"urls": f"stun:turn.example.test:{TURN_PORT}"}
    assert turn["urls"] == [f"turn:turn.example.test:{TURN_PORT}?transport=udp",
                            f"turn:turn.example.test:{TURN_PORT}?transport=tcp"]
    assert (turn["username"], turn["credential"]) == TurnCredentials("secret", clock=lambda: 1000)
    assert turn["username"] == "4600"

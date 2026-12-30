"""PIN pairing (routes.Pair, server.PairRequests, agent.Pairing): a PC asks, the dashboard types the PIN the PC
shows, the PC gets the agent token once. The PIN and the poll id never reach the dashboard."""

from __future__ import annotations

import json
import threading
from unittest.mock import Mock

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME

from automaton_manager.agent import Pairing
from automaton_manager.agent.AgentConfig import AgentConfig
from automaton_manager.Main import Main
from automaton_manager.server.access import PairRequests

ASK = {"clientId": FAKE_CLIENT_ID, "name": FAKE_CLIENT_NAME}


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def _Ask(client, clientId: str = FAKE_CLIENT_ID) -> dict:
    answer = client.post("/api/pair/request", json={**ASK, "clientId": clientId})
    assert answer.status_code == 200, answer.text
    return answer.json()


def _PendingId(client) -> str:
    pending = client.get("/api/pair/pending").json()["pending"]
    assert len(pending) == 1
    return pending[0]["id"]


def _WrongPin(pin: str) -> str:
    return f"{(int(pin) + 1) % 10000:04d}"


def test_AskingNeedsNoSessionAndGivesAPinAndASecretPollId(client):
    client.cookies.clear()
    asked = _Ask(client)
    assert (len(asked["pin"]) == 4) and asked["pin"].isdigit()
    assert len(asked["pollId"]) >= 40
    assert asked["expiresIn"] == 600
    assert client.get(f"/api/pair/request/{asked['pollId']}").json() == {"state": "pending"}
    assert client.get("/api/pair/pending").status_code == 401


def test_ThePendingListNeverShowsThePinOrThePollId(client):
    asked = _Ask(client)
    raw = client.get("/api/pair/pending").text
    pending = json.loads(raw)["pending"]
    assert set(pending[0]) == {"id", "name", "clientId", "createdAt"}
    assert pending[0]["name"] == FAKE_CLIENT_NAME
    assert asked["pollId"] not in raw
    assert f'"{asked["pin"]}"' not in raw
    assert pending[0]["id"] != asked["pollId"]


def test_AWrongPinIsRefusedThenTheRightOneHandsTheTokenOutOnce(client, serverConfig):
    asked = _Ask(client)
    requestId = _PendingId(client)
    wrong = client.post("/api/pair/approve", json={"id": requestId, "pin": _WrongPin(asked["pin"])})
    assert wrong.status_code == 400
    assert wrong.json()["detail"] == "Wrong PIN. 2 attempts left."
    assert client.get(f"/api/pair/request/{asked['pollId']}").json() == {"state": "pending"}

    assert client.post("/api/pair/approve", json={"id": requestId, "pin": asked["pin"]}).json() == {"ok": True}
    assert client.get("/api/pair/pending").json() == {"pending": []}
    approved = client.get(f"/api/pair/request/{asked['pollId']}").json()
    assert approved == {"state": "approved", "agentToken": serverConfig.agentToken, "agentPath": "/ws/agent"}
    assert client.get(f"/api/pair/request/{asked['pollId']}").status_code == 404


def test_ThreeWrongPinsRejectTheRequest(client):
    asked = _Ask(client)
    requestId = _PendingId(client)
    wrong = _WrongPin(asked["pin"])
    for attempt in range(3):
        response = client.post("/api/pair/approve", json={"id": requestId, "pin": wrong})
        assert response.status_code == 400
        if attempt == 1:
            assert response.json()["detail"] == "Wrong PIN. 1 attempt left."
    assert client.get("/api/pair/pending").json() == {"pending": []}
    assert client.post("/api/pair/approve", json={"id": requestId, "pin": asked["pin"]}).status_code == 404
    assert client.get(f"/api/pair/request/{asked['pollId']}").json() == {"state": "rejected"}


def test_RejectEndsTheRequest(client):
    asked = _Ask(client)
    requestId = _PendingId(client)
    assert client.post("/api/pair/reject", json={"id": requestId}).json() == {"ok": True}
    assert client.post("/api/pair/reject", json={"id": requestId}).status_code == 404
    assert client.get(f"/api/pair/request/{asked['pollId']}").json() == {"state": "rejected"}
    assert client.get(f"/api/pair/request/{asked['pollId']}").status_code == 404


def test_ARequestExpiresAfterTenMinutes(client):
    clock = FakeClock()
    client.app.state.context.pairing = PairRequests.PairRequests(clock=clock)
    asked = _Ask(client)
    requestId = _PendingId(client)
    clock.now += 599
    assert client.get(f"/api/pair/request/{asked['pollId']}").json() == {"state": "pending"}
    clock.now += 1
    assert client.get("/api/pair/pending").json() == {"pending": []}
    assert client.post("/api/pair/approve", json={"id": requestId, "pin": asked["pin"]}).status_code == 404
    assert client.get(f"/api/pair/request/{asked['pollId']}").json() == {"state": "expired"}


def test_AnUnknownPollIdIsNotFound(client):
    assert client.get("/api/pair/request/nothing-here").status_code == 404


def test_FivePendingPerAddressThenTooMany(client):
    for index in range(5):
        _Ask(client, f"pc-{index}")
    assert client.post("/api/pair/request", json={**ASK, "clientId": "pc-5"}).status_code == 429


def test_TwentyPendingInTotalThenTooMany():
    requests = PairRequests.PairRequests()
    for index in range(20):
        requests.Create(f"pc-{index}", FAKE_CLIENT_NAME, f"192.0.2.{index}")
    with pytest.raises(PairRequests.TooManyRequests):
        requests.Create(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "192.0.2.200")


def test_AnsweredRequestsFreeTheirSlot(client):
    for index in range(5):
        _Ask(client, f"pc-{index}")
    client.post("/api/pair/reject", json={"id": client.get("/api/pair/pending").json()["pending"][0]["id"]})
    _Ask(client)


@pytest.mark.parametrize(("text", "expected"), [
    ("automanager.example.com", "https://automanager.example.com"),
    ("  automanager.example.com/  ", "https://automanager.example.com"),
    ("http://192.0.2.7:8420", "http://192.0.2.7:8420"),
    ("http://192.0.2.7:8420/ws/agent", "http://192.0.2.7:8420"),
    ("wss://automanager.example.com/ws/agent", "https://automanager.example.com"),
])
def test_NormalizeServerUrl(text, expected):
    assert Pairing.NormalizeServerUrl(text) == expected


# ---- the client side against a real server ----

class Approver:
    """Plays the dashboard: once the PC shows its PIN, answers with approve, reject, or nothing."""

    def __init__(self, liveServer, action: str) -> None:
        self.liveServer = liveServer
        self.action = action
        self.pins: list[str] = []

    def __call__(self, pin: str) -> None:
        self.pins.append(pin)
        requestId = self.liveServer.http.get("/api/pair/pending").json()["pending"][0]["id"]
        if self.action == "approve":
            self.liveServer.http.post("/api/pair/approve", json={"id": requestId, "pin": pin}).raise_for_status()
        elif self.action == "reject":
            self.liveServer.http.post("/api/pair/reject", json={"id": requestId}).raise_for_status()


@pytest.fixture(autouse=True)
def _FastPolls(monkeypatch):
    monkeypatch.setattr(Pairing, "POLL_SECONDS", 0.05)


def test_RequestPairingReturnsTheAgentAddressAndToken(liveServer, serverConfig):
    approver = Approver(liveServer, "approve")
    result = Pairing.RequestPairing(liveServer.baseUrl + "/", FAKE_CLIENT_ID, FAKE_CLIENT_NAME, approver,
                                    threading.Event())
    assert len(approver.pins) == 1
    assert result == Pairing.PairResult(agentUrl=liveServer.agentUrl, agentToken=serverConfig.agentToken)


def test_RequestPairingRaisesWhenRejected(liveServer):
    with pytest.raises(Pairing.PairingFailed, match="rejected"):
        Pairing.RequestPairing(liveServer.baseUrl, FAKE_CLIENT_ID, FAKE_CLIENT_NAME, Approver(liveServer, "reject"),
                               threading.Event())


def test_RequestPairingStopsWhenCancelled(liveServer):
    cancel = threading.Event()
    approver = Approver(liveServer, "wait")
    threading.Timer(0.3, cancel.set).start()
    assert Pairing.RequestPairing(liveServer.baseUrl, FAKE_CLIENT_ID, FAKE_CLIENT_NAME, approver, cancel) is None
    assert liveServer.http.get("/api/pair/pending").json()["pending"] == []


def test_AskingAgainFromTheSamePcReplacesItsOpenRequest():
    from automaton_manager.server.access.PairRequests import PairRequests

    requests = PairRequests()
    first = requests.Create(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "lan")
    other = requests.Create("another-pc", "Other", "lan")
    second = requests.Create(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "lan")
    assert [entry["id"] for entry in requests.PendingList()] == [other.id, second.id]
    assert requests.Poll(first.pollId) is None


def test_RequestPairingRaisesWhenTheServerIsUnreachable(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", Mock(side_effect=ConnectionRefusedError()))
    with pytest.raises(Pairing.PairingFailed, match="Cannot reach"):
        Pairing.RequestPairing("http://127.0.0.1:9", FAKE_CLIENT_ID, FAKE_CLIENT_NAME, lambda pin: None,
                               threading.Event())


def test_ThePairCommandWritesAgentJson(liveServer, serverConfig, tmp_path, monkeypatch):
    approver = Approver(liveServer, "approve")
    monkeypatch.setattr("automaton_manager.Main._ShowPin", approver)
    agentDir = tmp_path / "agent"
    assert Main(["--data-dir", str(agentDir), "pair", liveServer.baseUrl]) == 0
    config = AgentConfig.Load(agentDir)
    assert (config.mode, config.managerUrl, config.agentToken) == ("server", liveServer.agentUrl,
                                                                   serverConfig.agentToken)

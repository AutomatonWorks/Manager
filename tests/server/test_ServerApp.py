import json

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, OFFLINE_SOURCES, LogIn, OfflineIcons
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from automaton_manager import VERSION
from automaton_manager.server.App import CreateApp
from automaton_manager.server.routes.access import AgentSocket
from automaton_manager.shared import WireProtocol

AUTH = {"Authorization": "Bearer test-agent-token"}


def _Hello(**overrides) -> str:
    data = {"protocol": WireProtocol.PROTOCOL_VERSION, "clientId": FAKE_CLIENT_ID, "name": FAKE_CLIENT_NAME,
            "version": "0.0.1"} | overrides
    return WireProtocol.Encode(WireProtocol.HELLO, data)


def test_HealthReportsTheVersion(client):
    assert client.get("/api/health").json() == {"status": "ok", "version": VERSION,
                                                "phoneAccess": {"mode": "off", "provider": "", "url": "",
                                                                "certExpires": "", "renewError": False}}


def test_NoClientsUntilAnAgentSaysHello(client):
    assert client.get("/api/clients").json() == {"clients": []}


def test_ClientPollOmitsOnlyUnchangedManifests(client):
    registry = client.app.state.context.registry
    registry.Connect("pc", "PC", "1")
    entry = {"id": "game", "status": {"state": "closed"}, "manifest": {"remoteSettings": {"version": 1}}}
    registry.SetAutomatons("pc", [entry])
    first = client.get("/api/clients", headers={"X-Manifest-Revision": "-"}).json()
    assert first["clients"][0]["automatons"] == [entry]
    headers = {"X-Manifest-Revision": first["manifestRevision"]}
    running = {**entry, "status": {"state": "running"}}
    registry.SetAutomatons("pc", [running])
    poll = client.get("/api/clients", headers=headers).json()
    assert poll["manifestRevision"] == first["manifestRevision"]
    assert poll["clients"][0]["automatons"] == [{"id": "game", "status": running["status"]}]
    assert client.get("/api/clients").json()["clients"][0]["automatons"] == [running]
    changed = {**running, "manifest": {"remoteSettings": {"version": 2}}}
    registry.SetAutomatons("pc", [changed])
    updated = client.get("/api/clients", headers=headers).json()
    assert updated["manifestRevision"] != first["manifestRevision"]
    assert updated["clients"][0]["automatons"] == [changed]


def test_WrongTokenIsRefusedBeforeTheHandshake(client):
    with (pytest.raises(WebSocketDisconnect) as refused,
          client.websocket_connect("/ws/agent", headers={"Authorization": "Bearer wrong"})):
        pass
    assert refused.value.code == AgentSocket.CLOSE_BAD_TOKEN


def test_HelloRegistersAndLeavingLeavesItOffline(client):
    with client.websocket_connect("/ws/agent", headers=AUTH) as socket:
        socket.send_text(_Hello())
        welcome = WireProtocol.Decode(socket.receive_text())
        assert welcome.verb == WireProtocol.WELCOME
        assert welcome.data["version"] == VERSION
        clients = client.get("/api/clients").json()["clients"]
        assert [(entry["clientId"], entry["name"], entry["online"]) for entry in clients] == \
            [(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, True)]
    [left] = client.get("/api/clients").json()["clients"]
    assert (left["clientId"], left["online"]) == (FAKE_CLIENT_ID, False)


def test_AKnownClientSurvivesARestartAndCanBeForgotten(client, serverConfig, tmp_path):
    with client.websocket_connect("/ws/agent", headers=AUTH) as socket:
        socket.send_text(_Hello())
        socket.receive_text()
    with TestClient(CreateApp(serverConfig, tmp_path / "data", webDir=tmp_path / "no-web",
                              calendarSources=OFFLINE_SOURCES, iconFetcher=OfflineIcons)) as restarted:
        LogIn(restarted)
        [known] = restarted.get("/api/clients").json()["clients"]
        assert (known["name"], known["online"]) == (FAKE_CLIENT_NAME, False)
        assert restarted.delete(f"/api/clients/{FAKE_CLIENT_ID}").json() == {"ok": True}
        assert restarted.get("/api/clients").json() == {"clients": []}
        assert restarted.delete(f"/api/clients/{FAKE_CLIENT_ID}").status_code == 404


@pytest.mark.parametrize(("first", "code"), [
    (WireProtocol.Encode(WireProtocol.HEARTBEAT), AgentSocket.CLOSE_BAD_HELLO),
    (_Hello(name=""), AgentSocket.CLOSE_BAD_HELLO),
    ("not json", AgentSocket.CLOSE_BAD_HELLO),
    (_Hello(protocol=WireProtocol.PROTOCOL_VERSION + 1), AgentSocket.CLOSE_PROTOCOL),
])
def test_BadHelloIsRejectedWithAReason(client, first, code):
    with client.websocket_connect("/ws/agent", headers=AUTH) as socket:
        socket.send_text(first)
        rejected = json.loads(socket.receive_text())
        assert rejected["verb"] == WireProtocol.REJECTED
        assert rejected["data"]["reason"] != ""
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_text()
        assert closed.value.code == code
    assert client.get("/api/clients").json() == {"clients": []}

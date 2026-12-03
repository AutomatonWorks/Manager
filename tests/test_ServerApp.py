import json

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME
from starlette.websockets import WebSocketDisconnect

from automaton_manager import VERSION
from automaton_manager.server.routes import AgentSocket
from automaton_manager.shared import WireProtocol

AUTH = {"Authorization": "Bearer test-agent-token"}


def _Hello(**overrides) -> str:
    data = {"protocol": WireProtocol.PROTOCOL_VERSION, "clientId": FAKE_CLIENT_ID, "name": FAKE_CLIENT_NAME,
            "version": "0.0.1"} | overrides
    return WireProtocol.Encode(WireProtocol.HELLO, data)


def test_HealthReportsTheVersion(client):
    assert client.get("/api/health").json() == {"status": "ok", "version": VERSION}


def test_NoClientsUntilAnAgentSaysHello(client):
    assert client.get("/api/clients").json() == {"clients": []}


def test_WrongTokenIsRefusedBeforeTheHandshake(client):
    with (pytest.raises(WebSocketDisconnect) as refused,
          client.websocket_connect("/ws/agent", headers={"Authorization": "Bearer wrong"})):
        pass
    assert refused.value.code == AgentSocket.CLOSE_BAD_TOKEN


def test_HelloRegistersAndLeavingUnregisters(client):
    with client.websocket_connect("/ws/agent", headers=AUTH) as socket:
        socket.send_text(_Hello())
        welcome = WireProtocol.Decode(socket.receive_text())
        assert welcome.verb == WireProtocol.WELCOME
        assert welcome.data["version"] == VERSION
        clients = client.get("/api/clients").json()["clients"]
        assert [(entry["clientId"], entry["name"]) for entry in clients] == [(FAKE_CLIENT_ID, FAKE_CLIENT_NAME)]
    assert client.get("/api/clients").json() == {"clients": []}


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

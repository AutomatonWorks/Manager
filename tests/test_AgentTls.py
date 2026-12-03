"""The agent link needs TLS, written before the code (security rules get their tests first). A server takes agents
only over wss:// (TLS ends at the reverse proxy, which says so in X-Forwarded-Proto); plain ws:// is only for the
standalone manager's own agent on loopback. The agent refuses to send its token over plain ws:// to another host."""

from __future__ import annotations

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN, OFFLINE_SOURCES, OfflineIcons, OfflinePages
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from automaton_manager.agent.Agent import Agent
from automaton_manager.server.App import CreateApp, ListenOptions
from automaton_manager.server.routes import AgentSocket
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.shared import WireProtocol
from automaton_manager.shared.AgentUrl import AgentUrlProblem

AUTH = {"Authorization": f"Bearer {FAKE_TOKEN}"}


def _Hello() -> str:
    return WireProtocol.Encode(WireProtocol.HELLO, {"protocol": WireProtocol.PROTOCOL_VERSION, "clientId": FAKE_CLIENT_ID,
                                                    "name": FAKE_CLIENT_NAME, "version": "0.0.1"})


@pytest.fixture
def server(serverConfig, tmp_path):
    with TestClient(CreateApp(serverConfig, tmp_path / "data", webDir=tmp_path / "no-web",
                              calendarSources=OFFLINE_SOURCES, iconFetcher=OfflineIcons,
                              pageFetcher=OfflinePages)) as testClient:
        yield testClient


def test_APlainAgentLinkIsRefusedEvenWithTheRightToken(server):
    with pytest.raises(WebSocketDisconnect) as refused, server.websocket_connect("ws://testserver/ws/agent", headers=AUTH):
        pass
    assert refused.value.code == AgentSocket.CLOSE_NEEDS_TLS


def test_ATlsAgentLinkIsAccepted(server):
    with server.websocket_connect("wss://testserver/ws/agent", headers=AUTH) as socket:
        socket.send_text(_Hello())
        assert WireProtocol.Decode(socket.receive_text()).verb == WireProtocol.WELCOME


def test_TheStandaloneExceptionIsOnlyForLoopback(serverConfig, tmp_path):
    # the standalone manager takes its own agent over plain ws:// on loopback (test_Agent connects that way); the
    # TestClient's peer is not loopback, so it is refused even there
    app = CreateApp(serverConfig, tmp_path / "data", webDir=tmp_path / "no-web", calendarSources=OFFLINE_SOURCES,
                    iconFetcher=OfflineIcons, pageFetcher=OfflinePages, plainLoopbackAgents=True)
    with (TestClient(app) as testClient, pytest.raises(WebSocketDisconnect) as refused,
          testClient.websocket_connect("ws://testserver/ws/agent", headers=AUTH)):
        pass
    assert refused.value.code == AgentSocket.CLOSE_NEEDS_TLS


@pytest.mark.parametrize(("url", "allowed"), [
    ("wss://manager.example/ws/agent", True),
    ("ws://127.0.0.1:8420/ws/agent", True),
    ("ws://localhost:8420/ws/agent", True),
    ("ws://[::1]:8420/ws/agent", True),
    ("ws://manager.example/ws/agent", False),
    ("ws://10.0.0.5:8421/ws/agent", False),
    ("ws://127.example/ws/agent", False),
    ("https://manager.example/ws/agent", False),
    ("", False),
])
def test_TheAgentOnlySendsItsTokenOverTlsOrLoopback(url, allowed):
    assert (AgentUrlProblem(url) == "") is allowed
    if not allowed:
        with pytest.raises(ValueError):
            Agent(url, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME)


def test_OnlyTheConfiguredProxiesMayClaimHttps():
    assert ListenOptions(ServerConfig()) == {"proxy_headers": True, "forwarded_allow_ips": []}
    options = ListenOptions(ServerConfig(trustedProxies=["10.0.0.2"]))
    assert options == {"proxy_headers": True, "forwarded_allow_ips": ["10.0.0.2"]}

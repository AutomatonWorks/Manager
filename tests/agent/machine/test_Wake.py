"""Wake-on-LAN (Ultra's tests/test_wake_routes.py and test_agent_net_mac.py): the MAC the agent reports, the MAC set on
the dashboard, the Wake PC route and a command sent with wake. The packet is recorded, never sent. Invented MACs."""

import asyncio
import socket
import time

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN

from automaton_manager.agent.Agent import Agent
from automaton_manager.agent.machine import LanAddress

REPORTED = "02:00:00:00:00:01"
CONFIGURED = "02:00:00:00:00:AA"


def _Packet(mac):
    return (b"\xff" * 6) + (bytes.fromhex(mac.replace(":", "")) * 16)


@pytest.fixture
def rig(client):
    sent = []
    client.app.state.context.sendPacket = sent.append
    return client, sent


def _Known(client, mac):
    registry = client.app.state.context.registry
    registry.Disconnect(registry.Connect(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "1.0", mac))


def _WakeRoute(client):
    return client.post(f"/api/clients/{FAKE_CLIENT_ID}/wake")


def _Dispatch(client):
    return client.post(f"/api/clients/{FAKE_CLIENT_ID}/command",
                       json={"action": "close_game", "data": {"automaton": "Test"}, "wake": True, "wakeTimeout": 0})


def test_NoMacFailsBothPathsAlike(rig):
    client, sent = rig
    _Known(client, "")
    replies = [_WakeRoute(client), _Dispatch(client)]
    assert [reply.status_code for reply in replies] == [400, 400]
    assert replies[0].json() == replies[1].json()
    assert sent == []


def test_TheReportedMacIsWokenAndAWakeThatNeverComesOnlineTimesOut(rig):
    client, sent = rig
    _Known(client, REPORTED)
    assert _WakeRoute(client).json() == {"ok": True, "mac": REPORTED}
    response = _Dispatch(client)
    assert (response.status_code, response.json()["detail"]) == (504, "client did not come online after WoL (try the relay)")
    assert sent == [_Packet(REPORTED)] * 2


def test_AConfiguredMacWinsOnBothPathsAndBlankClearsIt(rig):
    client, sent = rig
    _Known(client, REPORTED)
    reply = client.put(f"/api/clients/{FAKE_CLIENT_ID}/wol_mac", json={"mac": f" {CONFIGURED} "}).json()
    assert reply == {"ok": True, "wolMacs": {FAKE_CLIENT_ID: CONFIGURED}}
    assert client.get("/api/wol_macs").json() == {"wolMacs": {FAKE_CLIENT_ID: CONFIGURED}}
    assert _WakeRoute(client).json()["mac"] == CONFIGURED
    assert _Dispatch(client).status_code == 504
    assert sent == [_Packet(CONFIGURED)] * 2
    client.put(f"/api/clients/{FAKE_CLIENT_ID}/wol_mac", json={"mac": ""})
    assert _WakeRoute(client).json()["mac"] == REPORTED


def test_AMalformedMacIsA502(rig):
    client, sent = rig
    _Known(client, "not-a-mac")
    response = _WakeRoute(client)
    assert (response.status_code, response.json()["detail"].startswith("WoL failed: ")) == (502, True)
    assert sent == []


def test_AnOfflineCommandWithoutWakeIsNotConnected(rig):
    client, sent = rig
    _Known(client, REPORTED)
    response = client.post(f"/api/clients/{FAKE_CLIENT_ID}/command", json={"action": "refresh"})
    assert response.status_code == 409
    assert sent == []


def test_TheAgentReportsItsMacAndTheManagerKeepsItOffline(liveServer):
    agent = Agent(liveServer.agentUrl, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME, mac=lambda: REPORTED)

    async def Scenario():
        task = asyncio.create_task(agent.Run())
        await asyncio.wait_for(agent.connected.wait(), 5)
        macs = await asyncio.to_thread(lambda: [entry["mac"] for entry in liveServer.Clients()])
        task.cancel()
        return macs

    assert asyncio.run(Scenario()) == [REPORTED]
    deadline = time.monotonic() + 5
    while liveServer.Clients()[0]["online"]:
        assert time.monotonic() < deadline
        time.sleep(0.05)
    assert liveServer.Clients()[0]["mac"] == REPORTED


def _Addresses(*pairs):
    return lambda: list(pairs)


def test_TheMacIsTheAdapterThatCarriesTheLanNotAVirtualOne():
    adapters = _Addresses(("00-50-56-C0-00-08", ["192.168.56.1"]), ("aa-bb-cc-00-11-22", ["10.0.0.5"]))
    assert LanAddress.LanMac(lambda: "10.0.0.5", adapters, lambda: 0) == "AA:BB:CC:00:11:22"


def test_TheMacFallsBackToTheNodeWhenOffline():
    def Offline():
        raise OSError("no route")

    assert LanAddress.LanMac(Offline, _Addresses(), lambda: 0x0050_56C0_0008) == "00:50:56:C0:00:08"


def test_TheMacFallsBackToTheNodeWhenNoAdapterMatches():
    adapters = _Addresses(("AA:BB:CC:DD:EE:FF", ["10.0.0.9"]))
    assert LanAddress.LanMac(lambda: "10.0.0.5", adapters, lambda: 0x0050_56C0_0008) == "00:50:56:C0:00:08"


def test_TheSystemLookupGivesAWellFormedMac():
    mac = LanAddress.LanMac()
    assert len(bytes.fromhex(mac.replace(":", ""))) == 6
    socket.inet_aton(LanAddress.ROUTE_PROBE[0])

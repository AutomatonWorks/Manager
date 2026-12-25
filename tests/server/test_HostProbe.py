"""The host probe (Ultra's registry.py HostProbe): the LAN IP the agent reports, the ping of every disconnected client's
last known IP, and hostReachable in the client list. The ping is injected; invented addresses only."""

import asyncio

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN

from automaton_manager.agent.Agent import Agent
from automaton_manager.agent.machine import LanAddress
from automaton_manager.agent.windows import NetAdapters
from automaton_manager.server.clients import HostProbe
from automaton_manager.server.clients.ClientRegistry import ClientRegistry, ProbeableIp

LAN_IP = "192.168.77.20"
OTHER_CLIENT = "fedcba9876543210fedcba9876543210"


def _Entry(registry, clientId=FAKE_CLIENT_ID):
    return next(entry for entry in registry.List() if entry["clientId"] == clientId)


def _Probe(registry, answers, monkeypatch):
    """One probe pass; returns the IPs it pinged."""
    pinged = []
    monkeypatch.setattr(HostProbe, "INTERVAL_SECONDS", 0)

    def Ping(ip):
        pinged.append(ip)
        return answers.get(ip, False)

    async def Scenario():
        task = asyncio.create_task(HostProbe.RunHostProbe(registry, Ping))
        while not pinged:
            await asyncio.sleep(0.01)
        task.cancel()

    asyncio.run(asyncio.wait_for(Scenario(), 5))
    return pinged


def test_ADisconnectedPcThatAnswersReadsAsOnAndOneThatDoesNotAsOff(tmp_path, monkeypatch):
    registry = ClientRegistry(tmp_path)
    registry.Disconnect(registry.Connect(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "1.0", ip=LAN_IP))
    assert _Entry(registry)["hostReachable"] is False
    assert set(_Probe(registry, {LAN_IP: True}, monkeypatch)) == {LAN_IP}
    assert _Entry(registry)["hostReachable"] is True
    _Probe(registry, {}, monkeypatch)
    assert _Entry(registry)["hostReachable"] is False


def test_AConnectedPcIsNeverPingedAndReadsNone(tmp_path, monkeypatch):
    registry = ClientRegistry(tmp_path)
    registry.Connect(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "1.0", ip=LAN_IP)
    registry.Disconnect(registry.Connect(OTHER_CLIENT, "OTHER-PC", "1.0", ip="192.168.77.21"))
    assert set(_Probe(registry, {}, monkeypatch)) == {"192.168.77.21"}
    assert _Entry(registry)["hostReachable"] is None


def test_ThePcIsPingedAtTheIpItLastReportedEvenAfterARestart(tmp_path):
    registry = ClientRegistry(tmp_path)
    registry.Disconnect(registry.Connect(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "1.0", ip=LAN_IP))
    # a reconnect that reports no IP keeps the last one
    registry.Disconnect(registry.Connect(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "1.0"))
    assert ClientRegistry(tmp_path).OfflineWithIp() == [(FAKE_CLIENT_ID, LAN_IP)]


@pytest.mark.parametrize("bad", ["", "127.0.0.1", "0.0.0.0", "::1", "fe80::1", "not-an-ip"])
def test_AnAddressThatWouldAnswerForTheManagerItselfIsNeverPinged(tmp_path, bad):
    assert ProbeableIp(bad) == ""
    registry = ClientRegistry(tmp_path)
    registry.Disconnect(registry.Connect(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "1.0", ip=bad))
    assert registry.OfflineWithIp() == []


def test_TheAgentReportsItsLanIpInTheHello(liveServer):
    agent = Agent(liveServer.agentUrl, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME, mac=lambda: "", ip=lambda: LAN_IP)

    async def Scenario():
        task = asyncio.create_task(agent.Run())
        await asyncio.wait_for(agent.connected.wait(), 5)
        entries = await asyncio.to_thread(liveServer.Clients)
        task.cancel()
        return entries

    entry = asyncio.run(Scenario())[0]
    assert (entry["ip"], entry["hostReachable"]) == (LAN_IP, None)


def test_TheLanIpIsEmptyWithNoRoute():
    def Offline():
        raise OSError("no route")

    assert LanAddress.LanIp(Offline) == ""
    assert LanAddress.LanIp(lambda: LAN_IP) == LAN_IP


def test_ATunnelAddressIsToldFromTheLanOnesAndUnreadableAdaptersMeanNone():
    def Unreadable():
        raise OSError("no adapters")

    assert LanAddress.IsTunnel("10.8.0.2", lambda: ["10.8.0.2"])
    assert not LanAddress.IsTunnel(LAN_IP, lambda: ["10.8.0.2"])
    assert not LanAddress.IsTunnel(LAN_IP, Unreadable)


@pytest.mark.parametrize(("ifType", "mac", "expected"), [
    (6, b"\x02\x11\x22\x33\x44\x55", False), (71, b"\x02\x11\x22\x33\x44\x55", False),
    (53, b"", True), (23, b"", True), (131, b"", True), (6, b"\x00\xff\x22\x33\x44\x55", True)])
def test_VpnAdaptersAreToldByTypeOrTapMac(ifType, mac, expected):
    assert NetAdapters.IsTunnelAdapter(ifType, mac) is expected

"""The name following this machine's LAN address between upkeep passes: moved as soon as it changes, retried with a
growing wait while the provider is out of reach, left alone behind a VPN."""

from __future__ import annotations

import logging
import time

import pytest
from conftest import LogIn
from FakePhoneAccess import LAN_IP, Rig, Service, StartDdns

from automaton_manager.phoneaccess import PhoneAccessService
from automaton_manager.phoneaccess.dns.DnsProvider import PROVIDER_UNREACHABLE, ProviderFailed
from automaton_manager.phoneaccess.PhoneAccessConfig import PhoneAccessConfig

NEW_IP = "192.0.2.77"
OTHER_IP = "192.0.2.78"
TUNNEL_IP = "198.51.100.9"


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path / "data")


@pytest.fixture
def client(rig):
    # the background loop stays out of the way: these tests make the checks themselves
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(PhoneAccessService, "ADDRESS_CHECK_SECONDS", 3600)
        with rig.Client() as testClient:
            yield LogIn(testClient)


def _Check(client) -> None:
    client.portal.call(Service(client).CheckAddress)


def _Sent(rig) -> list[str]:
    return [call[1] for call in rig.provider.calls if call[0] == "SetAddress"]


def _GoOffline(rig) -> None:
    rig.provider.failures["SetAddress"] = ProviderFailed(PROVIDER_UNREACHABLE, "getaddrinfo failed")


def test_AChangedAddressIsSentOnceAndSaved(rig, client):
    StartDdns(client)
    _Check(client)
    assert _Sent(rig) == [LAN_IP]
    rig.lanIp = NEW_IP
    _Check(client)
    _Check(client)
    assert _Sent(rig) == [LAN_IP, NEW_IP]
    assert PhoneAccessConfig.Load(rig.dataDir).pointsAt == NEW_IP


def test_AChangeWhileOfflineIsRetriedWithAGrowingWaitAndLoggedOnce(rig, client, caplog):
    StartDdns(client)
    _GoOffline(rig)
    rig.lanIp = NEW_IP
    start = rig.now
    attempts = []
    with caplog.at_level(logging.WARNING, "automaton_manager.phoneaccess"):
        for second in range(0, 240, 5):
            rig.now = start + second
            before = len(_Sent(rig))
            _Check(client)
            if len(_Sent(rig)) > before:
                attempts.append(second)
    assert attempts == [0, 5, 15, 35, 75, 135, 195]
    assert sum("could not move" in record.message for record in caplog.records) == 1
    rig.provider.failures.clear()
    rig.now += 60
    _Check(client)
    assert PhoneAccessConfig.Load(rig.dataDir).pointsAt == NEW_IP


def test_AnotherAddressIsTriedAtOnceAfterAFailure(rig, client):
    StartDdns(client)
    _GoOffline(rig)
    rig.lanIp = NEW_IP
    _Check(client)
    rig.provider.failures.clear()
    rig.lanIp = OTHER_IP
    _Check(client)
    assert _Sent(rig) == [LAN_IP, NEW_IP, OTHER_IP]


def test_AClockSetBackDoesNotHoldTheRetry(rig, client):
    StartDdns(client)
    _GoOffline(rig)
    rig.lanIp = NEW_IP
    _Check(client)
    rig.provider.failures.clear()
    rig.now -= 3600
    _Check(client)
    assert PhoneAccessConfig.Load(rig.dataDir).pointsAt == NEW_IP


def test_AVpnTakingTheRouteLeavesTheNameWhereItIs(rig, client):
    StartDdns(client)
    rig.tunnels = [TUNNEL_IP]
    rig.lanIp = TUNNEL_IP
    _Check(client)
    rig.lanIp = LAN_IP
    _Check(client)
    assert _Sent(rig) == [LAN_IP]


def test_TheLoopNoticesAChangeBetweenUpkeepPasses(rig, monkeypatch):
    monkeypatch.setattr(PhoneAccessService, "ADDRESS_CHECK_SECONDS", 0.02)
    with rig.Client() as testClient:
        StartDdns(LogIn(testClient))
        rig.lanIp = NEW_IP
        deadline = time.monotonic() + 5
        while _Sent(rig)[-1] != NEW_IP:
            assert time.monotonic() < deadline, "the loop never sent the new address"
            time.sleep(0.02)

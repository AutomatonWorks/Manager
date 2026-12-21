"""What keeps phone access working after the wizard: renewal with 30 days left (served to new connections without a
restart), a failed renewal kept in renewError and retried a day later, the name following a changed LAN address,
the address sent again once it is 30 days old, the nonces' lifetime, and an HTTPS listener that leaves Ctrl+C to the main server."""

from __future__ import annotations

import asyncio
import json
import signal
import time

import pytest
from conftest import LogIn
from FakePhoneAccess import LAN_IP, NAME, Rig, ServedCert, Service, StartDdns

from automaton_manager.phoneaccess.certificates import CertFiles
from automaton_manager.phoneaccess.certificates.Nonces import LIFETIME_SECONDS, MAX_KEPT, Nonces
from automaton_manager.phoneaccess.dns.DnsProvider import PROVIDER_UNREACHABLE, ProviderFailed
from automaton_manager.phoneaccess.HttpsListener import HttpsListener
from automaton_manager.phoneaccess.PhoneAccessConfig import FILE_NAME, PhoneAccessConfig

DAY = 86400


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path / "data")


@pytest.fixture
def client(rig):
    with rig.Client() as testClient:
        yield LogIn(testClient)


def _Upkeep(client) -> dict:
    client.portal.call(Service(client).CheckOnce)
    return client.get("/api/phone-access").json()


def _AddressCalls(rig) -> int:
    return sum(1 for call in rig.provider.calls if call[0] == "SetAddress")


def _AddressUpdated(rig) -> float:
    return PhoneAccessConfig.Load(rig.dataDir).addressUpdated


def test_NothingIsRenewedEarlyAndACertificateNearItsEndIsServedRenewed(rig, client):
    status = StartDdns(client)
    first = ServedCert(status["port"], rig.acme.ca.pem)
    rig.now += 50 * DAY
    assert (_Upkeep(client)["certExpires"], rig.acme.orders) == (status["certExpires"], 1)
    addresses = _AddressCalls(rig)
    rig.acme.certDays = 120
    rig.now += 15 * DAY
    renewed = _Upkeep(client)
    assert rig.acme.orders == 2
    # the renewal's TXT is no address update, and the address itself went out 15 days ago
    assert _AddressCalls(rig) == addresses
    assert renewed["certExpires"] > status["certExpires"]
    assert (renewed["port"], renewed["renewError"]) == (status["port"], "")
    served = ServedCert(status["port"], rig.acme.ca.pem)
    assert served.serial_number != first.serial_number
    assert served.not_valid_after_utc.date().isoformat() == renewed["certExpires"]


def test_AFailedRenewalIsReportedAndRetriedADayLater(rig, client):
    status = StartDdns(client)
    rig.acme.refuseOrders = True
    rig.now += 70 * DAY
    failed = _Upkeep(client)
    assert "acmeFailed" in failed["renewError"]
    assert client.get("/api/health").json()["phoneAccess"]["renewError"] is True
    rig.now += DAY / 2
    _Upkeep(client)
    assert rig.acme.orders == 2
    rig.acme.refuseOrders = False
    rig.now += DAY
    fixed = _Upkeep(client)
    assert (rig.acme.orders, fixed["renewError"]) == (3, "")
    assert fixed["certExpires"] >= status["certExpires"]


def test_TheNameFollowsTheLanAddressOnlyWhenNoIpWasGiven(rig, client):
    StartDdns(client)
    rig.lanIp = "192.0.2.77"
    rig.now += DAY
    assert _Upkeep(client)["ip"] == "192.0.2.77"
    assert rig.provider.calls[-1] == ("SetAddress", "192.0.2.77")
    assert _AddressUpdated(rig) == rig.now
    calls = len(rig.provider.calls)
    _Upkeep(client)
    assert len(rig.provider.calls) == calls
    StartDdns(client, ip="198.51.100.7")
    rig.lanIp = "192.0.2.99"
    assert _Upkeep(client)["ip"] == "198.51.100.7"
    assert ("SetAddress", "192.0.2.99") not in rig.provider.calls


def test_ARenewalTxtCarriesTheAddressTheNamePointsAtNow(rig, client):
    StartDdns(client)
    rig.lanIp = "192.0.2.77"
    rig.now += 70 * DAY
    _Upkeep(client)
    assert [call[2] for call in rig.provider.calls if call[0] == "SetTxt"] == [LAN_IP, "192.0.2.77"]


def test_UpkeepUsesTheSavedTokenAfterARestart(rig, client):
    StartDdns(client)
    client.__exit__(None, None, None)
    with rig.Client() as restarted:
        rig.lanIp = "192.0.2.78"
        _Upkeep(LogIn(restarted))
    assert rig.provider.tokens[-1] == "invented-token"
    assert rig.provider.calls[-1] == ("SetAddress", "192.0.2.78")


def test_AnAddressIsSentAgainOnlyOnceItIsAMonthOld(rig, client):
    StartDdns(client)
    assert (_AddressCalls(rig), _AddressUpdated(rig)) == (1, rig.now)
    rig.now += 29 * DAY
    _Upkeep(client)
    assert _AddressCalls(rig) == 1
    rig.now += 2 * DAY
    _Upkeep(client)
    assert rig.provider.calls[-1] == ("SetAddress", LAN_IP)
    assert (_AddressCalls(rig), _AddressUpdated(rig)) == (2, rig.now)


def test_AFailedAddressRefreshIsRetriedADayLater(rig, client):
    StartDdns(client)
    setupTime = rig.now
    rig.provider.failures["SetAddress"] = ProviderFailed(PROVIDER_UNREACHABLE, "refused by the test")
    rig.now += 31 * DAY
    _Upkeep(client)
    assert (_AddressCalls(rig), _AddressUpdated(rig)) == (2, setupTime)
    rig.now += DAY / 2
    _Upkeep(client)
    assert _AddressCalls(rig) == 2
    del rig.provider.failures["SetAddress"]
    rig.now += DAY
    _Upkeep(client)
    assert (_AddressCalls(rig), _AddressUpdated(rig)) == (3, rig.now)


def test_AConfigWithoutAnAddressDateIsRefreshedAsTheManagerStarts(rig, client):
    StartDdns(client)
    client.__exit__(None, None, None)
    path = rig.dataDir / FILE_NAME
    saved = json.loads(path.read_text(encoding="utf-8"))
    del saved["addressUpdated"]
    path.write_text(json.dumps(saved), encoding="utf-8")
    with rig.Client():
        deadline = time.monotonic() + 5
        while _AddressUpdated(rig) != rig.now:
            assert time.monotonic() < deadline, "the first upkeep pass never sent the address"
            time.sleep(0.02)
    assert (_AddressCalls(rig), rig.provider.calls[-1]) == (2, ("SetAddress", LAN_IP))


def test_NoncesExpireAndOnlyAHandfulAreKept():
    now = [0.0]
    nonces = Nonces(clock=lambda: now[0])
    first = nonces.New()
    assert nonces.MarkSeen(first) and nonces.Seen(first)
    now[0] += LIFETIME_SECONDS + 1
    assert not nonces.Known(first)
    made = [nonces.New() for _ in range(MAX_KEPT + 2)]
    assert [nonces.Known(nonce) for nonce in made] == ([False] * 2) + ([True] * MAX_KEPT)
    assert not nonces.MarkSeen("never-handed-out")


def test_TheHttpsListenerLeavesTheSignalHandlersToTheMainServer(rig, client):
    status = StartDdns(client)
    client.__exit__(None, None, None)
    folder = CertFiles.Folder(rig.dataDir)

    async def StartAndLook():
        listener = HttpsListener(client.app, "127.0.0.1", (status["port"],))
        before = signal.getsignal(signal.SIGINT)
        await listener.Start(*CertFiles.CertPaths(folder))
        during = signal.getsignal(signal.SIGINT)
        served = await asyncio.to_thread(ServedCert, status["port"], rig.acme.ca.pem)
        await listener.Stop()
        return before, during, served, listener.running

    before, during, served, running = asyncio.run(StartAndLook())
    assert during is before
    assert served.subject.rfc4514_string() == f"CN={NAME}"
    assert running is False

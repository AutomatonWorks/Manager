"""Phone access through its routes: the login in front of them, the open probe/hello/websocket, the address mode,
the DDNS setup job (happy path and each failure code), turning it off, and the health field. Let's Encrypt, the DNS
provider and the public DNS are fakes (FakePhoneAccess); the HTTPS listener is real, on loopback."""

from __future__ import annotations

import socket
import threading

import pytest
from conftest import LogIn
from FakePhoneAccess import LAN_IP, NAME, TOKEN, FakeProvider, Rig, ServedCert, StartDdns, Steps, WaitForSetup

from automaton_manager.auth.SecretStore import SecretStore
from automaton_manager.phoneaccess.certificates import CertFiles
from automaton_manager.phoneaccess.dns.DnsProvider import (
    BAD_TOKEN,
    NAME_NOT_IN_ACCOUNT,
    PROVIDER_ERROR,
    PROVIDER_UNREACHABLE,
    ProviderFailed,
)
from automaton_manager.phoneaccess.PhoneAccessConfig import TOKEN_SECRET

OFF_STATUS = {"mode": "off", "url": "", "provider": "", "name": "", "ip": "", "port": 0, "certExpires": "",
              "renewError": "", "setup": {"running": False, "name": "", "steps": []}}
DONE = [("account", "done", ""), ("address", "done", ""), ("certificate", "done", ""), ("server", "done", "")]


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path / "data")


@pytest.fixture
def client(rig):
    with rig.Client() as testClient:
        yield LogIn(testClient)


def test_TheRoutesNeedALoginButProbeHelloAndTheSocket(rig):
    with rig.Client() as anonymous:
        for method, path in [("GET", "/api/phone-access"), ("PUT", "/api/phone-access/address"),
                             ("POST", "/api/phone-access/ddns"), ("DELETE", "/api/phone-access"),
                             ("POST", "/api/phone-access/nonce"), ("GET", "/api/phone-access/nonce/x")]:
            assert anonymous.request(method, path, json={}).status_code == 401, path
        assert anonymous.get("/api/phone-access/probe/unknown").status_code == 404
        assert anonymous.get("/api/phone-access/hello/unknown", follow_redirects=False).status_code == 303
        with anonymous.websocket_connect("/ws/probe") as probe:
            assert probe.receive_json() == {"ok": True}


def test_APairedPcsAgentTokenOpensPhoneAccessOnly(rig):
    with rig.Client() as anonymous:
        token = anonymous.app.state.context.config.agentToken
        paired = {"Authorization": f"Bearer {token}"}
        assert anonymous.get("/api/phone-access", headers=paired).status_code == 200
        assert anonymous.post("/api/phone-access/nonce", headers=paired).status_code == 200
        assert anonymous.get("/api/phone-access", headers={"Authorization": "Bearer invented"}).status_code == 401
        assert anonymous.get("/api/clients", headers=paired).status_code == 401


def test_ANonceIsProbedAndSeenOnceAPhoneSaysHello(client):
    nonce = client.post("/api/phone-access/nonce").json()["nonce"]
    assert client.get(f"/api/phone-access/probe/{nonce}").json() == {"ok": True}
    assert client.get(f"/api/phone-access/nonce/{nonce}").json() == {"phoneSeen": False}
    hello = client.get(f"/api/phone-access/hello/{nonce}", follow_redirects=False)
    assert (hello.status_code, hello.headers["location"]) == (303, "/")
    assert client.get(f"/api/phone-access/nonce/{nonce}").json() == {"phoneSeen": True}
    assert client.get("/api/phone-access/nonce/someone-elses").json() == {"phoneSeen": False}


def test_NothingSetUpAndHealthSaysSo(client):
    assert client.get("/api/phone-access").json() == OFF_STATUS
    assert client.get("/api/health").json()["phoneAccess"] == {"mode": "off", "provider": "", "url": "", "certExpires": "",
                                                               "renewError": False}


def test_AnAddressMustBeHttpsAndIsKeptAcrossRestarts(rig, client):
    assert client.put("/api/phone-access/address", json={"url": "http://invented.example/"}).status_code == 400
    assert client.put("/api/phone-access/address", json={"url": "https://"}).status_code == 400
    assert client.put("/api/phone-access/address", json={"url": "https://invented.example/"}).json() == {"ok": True}
    with rig.Client() as restarted:
        status = LogIn(restarted).get("/api/phone-access").json()
    assert (status["mode"], status["url"], status["port"]) == ("address", "https://invented.example/", 0)


def test_ADdnsSetupPointsTheNameGetsACertificateAndServesHttps(rig, client):
    status = StartDdns(client)
    assert Steps(status) == DONE
    assert {key: status[key] for key in ("mode", "url", "provider", "name", "ip", "port", "renewError")} == {
        "mode": "ddns", "url": f"https://{NAME}:{rig.ports[0]}/", "provider": "duckdns", "name": NAME,
        "ip": LAN_IP, "port": rig.ports[0], "renewError": ""}
    assert status["certExpires"] == ServedCert(rig.ports[0], rig.acme.ca.pem).not_valid_after_utc.date().isoformat()
    assert ("SetAddress", LAN_IP) in rig.provider.calls
    # the TXT carries the address too, for a provider whose TXT update would move the name otherwise
    assert [call[2] for call in rig.provider.calls if call[0] == "SetTxt"] == [LAN_IP]
    assert rig.provider.calls[-1] == ("ClearTxt",)
    assert SecretStore(rig.dataDir).Get(TOKEN_SECRET) == TOKEN
    assert client.get("/api/health").json()["phoneAccess"] == {"mode": "ddns", "provider": "duckdns", "url": status["url"],
                                                               "certExpires": status["certExpires"],
                                                               "renewError": False}


def test_AMyaddrSetupLearnsTheNameFromTheKey(rig, client):
    rig.provider.keyName = "invented-name.myaddr.tools"
    response = client.post("/api/phone-access/ddns", json={"provider": "myaddr", "name": "", "token": TOKEN, "ip": ""})
    assert response.status_code == 202
    status = WaitForSetup(client)
    assert Steps(status) == DONE
    assert (status["name"], status["setup"]["name"]) == ("invented-name.myaddr.tools", "invented-name.myaddr.tools")
    assert status["url"] == f"https://invented-name.myaddr.tools:{rig.ports[0]}/"
    served = ServedCert(status["port"], rig.acme.ca.pem, "invented-name.myaddr.tools")
    assert served.subject.rfc4514_string() == "CN=invented-name.myaddr.tools"


def test_AnIpGivenIsWhatTheNamePointsAt(rig, client):
    status = StartDdns(client, ip="198.51.100.7")
    assert status["ip"] == "198.51.100.7"
    assert ("SetAddress", "198.51.100.7") in rig.provider.calls


def test_ATakenFirstPortFallsBackWithANote(rig, client):
    with socket.socket() as squatter:
        squatter.bind(("127.0.0.1", rig.ports[0]))
        squatter.listen(1)
        status = StartDdns(client)
    assert Steps(status)[-1] == ("server", "done", "port443Taken")
    assert (status["port"], status["url"]) == (rig.ports[1], f"https://{NAME}:{rig.ports[1]}/")


def test_NoFreePortFailsTheServerStepAndLeavesNoCertificate(rig, client):
    squatters = [socket.socket() for _ in rig.ports]
    try:
        for squatter, port in zip(squatters, rig.ports, strict=True):
            squatter.bind(("127.0.0.1", port))
            squatter.listen(1)
        status = StartDdns(client)
    finally:
        for squatter in squatters:
            squatter.close()
    assert Steps(status)[-1] == ("server", "failed", "portsBusy")
    assert (status["mode"], status["port"]) == ("off", 0)
    assert not CertFiles.HasCert(CertFiles.Folder(rig.dataDir))
    assert SecretStore(rig.dataDir).Get(TOKEN_SECRET) is None


@pytest.mark.parametrize(("method", "code", "failedStep"), [
    ("CheckAccount", BAD_TOKEN, "account"),
    ("CheckAccount", NAME_NOT_IN_ACCOUNT, "account"),
    ("CheckAccount", PROVIDER_UNREACHABLE, "account"),
    ("SetAddress", PROVIDER_UNREACHABLE, "address"),
    ("SetAddress", PROVIDER_ERROR, "address"),
])
def test_AProviderFailureStopsTheJobAtItsStep(rig, client, method, code, failedStep):
    rig.provider.failures[method] = ProviderFailed(code, "refused by the test")
    status = StartDdns(client)
    states = {key: (state, stepCode) for key, state, stepCode in Steps(status)}
    assert states[failedStep] == ("failed", code)
    keys = [key for key, _, _ in Steps(status)]
    assert all(state == "pending" for key, (state, _) in states.items() if keys.index(key) > keys.index(failedStep))
    assert status["setup"]["steps"][keys.index(failedStep)]["detail"] == "refused by the test"
    assert status["mode"] == "off"


@pytest.mark.parametrize(("knob", "code"), [("refuseOrders", "acmeFailed"), ("unreachable", "acmeUnreachable"),
                                            ("txtHidden", "acmeFailed")])
def test_ALetsEncryptFailureFailsTheCertificateStep(rig, client, knob, code):
    setattr(rig.acme, knob, True)
    status = StartDdns(client)
    assert Steps(status)[2:] == [("certificate", "failed", code), ("server", "pending", "")]
    assert status["mode"] == "off"


def test_AFailedSetupLeavesTheWorkingOneAlone(rig, client):
    working = StartDdns(client)
    served = ServedCert(working["port"], rig.acme.ca.pem).serial_number
    rig.provider.failures["CheckAccount"] = ProviderFailed(BAD_TOKEN, "refused by the test")
    response = client.post("/api/phone-access/ddns", json={"provider": "dynu", "name": "other.invented.example",
                                                           "token": "another-token", "ip": ""})
    assert response.status_code == 202
    failed = WaitForSetup(client)
    assert Steps(failed)[0] == ("account", "failed", BAD_TOKEN)
    assert {key: failed[key] for key in ("mode", "url", "provider", "name", "port")} == {
        key: working[key] for key in ("mode", "url", "provider", "name", "port")}
    assert ServedCert(working["port"], rig.acme.ca.pem).serial_number == served
    assert SecretStore(rig.dataDir).Get(TOKEN_SECRET) == TOKEN


def test_ASecondSetupWhileOneRunsIsA409(rig, client, monkeypatch):
    release = threading.Event()
    blocking = FakeProvider.CheckAccount

    async def Blocked(self):
        import asyncio

        await asyncio.to_thread(release.wait, 10)
        return await blocking(self)

    monkeypatch.setattr(FakeProvider, "CheckAccount", Blocked)
    body = {"provider": "duckdns", "name": NAME, "token": TOKEN, "ip": ""}
    assert client.post("/api/phone-access/ddns", json=body).status_code == 202
    assert client.get("/api/phone-access").json()["setup"]["steps"][0]["state"] == "running"
    assert client.post("/api/phone-access/ddns", json=body).status_code == 409
    release.set()
    assert Steps(WaitForSetup(client)) == DONE


def test_BadSetupFieldsAreA400(client):
    for body in ({"provider": "noip", "name": NAME, "token": TOKEN}, {"provider": "duckdns", "name": "x", "token": TOKEN},
                 {"provider": "duckdns", "name": NAME, "token": " "}):
        assert client.post("/api/phone-access/ddns", json=body).status_code == 400


def test_TurningOffStopsHttpsAndForgetsCertificateAndToken(rig, client):
    status = StartDdns(client)
    assert client.delete("/api/phone-access").json() == {"ok": True}
    assert client.get("/api/phone-access").json() == OFF_STATUS
    assert not CertFiles.HasCert(CertFiles.Folder(rig.dataDir))
    assert SecretStore(rig.dataDir).Get(TOKEN_SECRET) is None
    with pytest.raises(OSError):
        ServedCert(status["port"], rig.acme.ca.pem)


def test_ASavedSetupServesAgainAfterARestart(rig, client):
    status = StartDdns(client)
    client.__exit__(None, None, None)
    with rig.Client() as restarted:
        again = LogIn(restarted).get("/api/phone-access").json()
        assert (again["mode"], again["port"], again["setup"]) == ("ddns", status["port"],
                                                                 {"running": False, "name": "", "steps": []})
        assert ServedCert(again["port"], rig.acme.ca.pem).not_valid_after_utc.date().isoformat() == \
            status["certExpires"]

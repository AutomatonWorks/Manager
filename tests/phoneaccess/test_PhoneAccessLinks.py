"""The phone access wizard's pieces without a window: the remote link against a fake opener playing the server (this
PC's agent token as a bearer token, the server's refusals), the local link against the fake service on its own loop,
the codes mapped to texts, the DNS services' names, the typed address and the QR code."""

from __future__ import annotations

import io
import json
import os
import urllib.error
import urllib.request
from collections.abc import Iterator
from email.message import Message
from urllib.parse import urlsplit
from urllib.response import addinfourl

import pytest
from FakePhoneService import FAKE_URL, FakePhoneService, ServiceLoop, Steps

from automaton_manager.desktop.phoneaccess import NetworkChecks, Providers, Strings
from automaton_manager.desktop.phoneaccess.RemoteLink import Answers, FetchHealth, RemoteLink
from automaton_manager.desktop.phoneaccess.ServiceLink import BadAddress, LinkFailed, LocalLink, SetupRunning
from automaton_manager.desktop.phoneaccess.SetupText import StepLine

# invented value: never a real token
AGENT_TOKEN = "invented-agent-token"


class FakeServer:
    """The paired server's routes the remote link uses, as the link's opener; `seen` records each request's method,
    path and Origin header. "dead" in the URL plays a server that does not answer."""

    def __init__(self) -> None:
        self.seen: list[tuple[str, str, str | None]] = []
        self.setupRunning = False

    def __call__(self, request: urllib.request.Request, _timeout: float):
        path = urlsplit(request.full_url).path
        if "dead" in request.full_url:
            raise urllib.error.URLError("connection refused")
        self.seen.append((request.get_method(), path, request.get_header("Origin")))
        body = json.loads(request.data or b"{}")
        code, answer = self._Route(request, path, body)
        if code >= 400:
            raise urllib.error.HTTPError(request.full_url, code, "refused", Message(),
                                         io.BytesIO(json.dumps(answer).encode()))
        return addinfourl(io.BytesIO(json.dumps(answer).encode()), Message(), request.full_url, code)

    def _Route(self, request: urllib.request.Request, path: str, body: dict) -> tuple[int, dict]:
        if path == "/api/health":
            return 200, {"status": "ok", "phoneAccess": {"url": FAKE_URL, "certExpires": "", "renewError": False}}
        if request.get_header("Authorization") != f"Bearer {AGENT_TOKEN}":
            return 401, {"detail": "Sign in first."}
        return self._PhoneAccess(request.get_method(), path, body)

    def _PhoneAccess(self, method: str, path: str, body: dict) -> tuple[int, dict]:
        routes = {
            ("GET", "/api/phone-access"): (200, {"mode": "off", "url": ""}),
            ("POST", "/api/phone-access/nonce"): (200, {"nonce": "n1"}),
            ("GET", "/api/phone-access/nonce/n1"): (200, {"phoneSeen": True}),
            ("DELETE", "/api/phone-access"): (200, {"ok": True}),
        }
        if (method, path) == ("PUT", "/api/phone-access/address"):
            if not body.get("url", "").startswith("https://"):
                return 400, {"detail": "It has to be an https address."}
            return 200, {"ok": True}
        if (method, path) == ("POST", "/api/phone-access/ddns"):
            return (409, {"detail": "A setup is running."}) if self.setupRunning else (202, {"ok": True})
        return routes.get((method, path), (404, {"detail": "Not Found"}))


SERVER_URL = "http://manager.example:8421/"
DEAD_URL = "http://dead.example:8421/"


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


def test_TheRemoteLinkCarriesThisPcsAgentToken(server: FakeServer) -> None:
    link = RemoteLink(SERVER_URL, AGENT_TOKEN, server)
    assert link.Status() == {"mode": "off", "url": ""}
    assert link.NewNonce() == "n1"
    assert link.NonceSeen("n1") is True
    link.SaveAddress("https://manager.example.com/")
    link.StartDdns("duckdns", "myname.duckdns.org", "invented-token", "192.168.2.12")
    link.TurnOff()
    # no Origin header: the server's AuthGate takes writes from a client that is not a browser
    assert all(origin is None for _method, _path, origin in server.seen)


def test_AnotherTokenIsRefused(server: FakeServer) -> None:
    with pytest.raises(LinkFailed, match="Sign in first"):
        RemoteLink(SERVER_URL, "invented-other-token", server).Status()


def test_TheRemoteLinkPassesTheServersRefusalsOn(server: FakeServer) -> None:
    link = RemoteLink(SERVER_URL, AGENT_TOKEN, server)
    with pytest.raises(BadAddress, match="https address"):
        link.SaveAddress("http://manager.example.com/")
    server.setupRunning = True
    with pytest.raises(SetupRunning):
        link.StartDdns("duckdns", "myname.duckdns.org", "invented-token", "")


def test_HealthIsOpenAndAnUnreachableServerDoesNotAnswer(server: FakeServer) -> None:
    assert FetchHealth(SERVER_URL, server)["phoneAccess"]["url"] == FAKE_URL
    assert Answers(SERVER_URL, server)
    assert not Answers(DEAD_URL, server)
    with pytest.raises(LinkFailed):
        RemoteLink(DEAD_URL, AGENT_TOKEN, server).Status()


class RunningBackend:
    def __init__(self, loop: ServiceLoop | None) -> None:
        self.loop = loop

    def RunningServer(self):
        return None if (self.loop is None) else self.loop.Running()


@pytest.fixture
def wired() -> Iterator[tuple[FakePhoneService, ServiceLoop]]:
    fake = FakePhoneService()
    loop = ServiceLoop(fake)
    yield fake, loop
    loop.Close()


def test_TheLocalLinkRunsTheServiceOnItsLoop(wired) -> None:
    fake, loop = wired
    link = LocalLink(RunningBackend(loop))
    link.SaveAddress("https://manager.example.com/")
    assert link.Status()["url"] == "https://manager.example.com/"
    nonce = link.NewNonce()
    assert not link.NonceSeen(nonce)
    fake.seen.add(nonce)
    assert link.NonceSeen(nonce)
    link.TurnOff()
    assert (fake.saved, fake.turnedOff, link.Status()["mode"]) == (["https://manager.example.com/"], 1, "off")


def test_TheLocalLinkMapsTheServicesErrors(wired) -> None:
    fake, loop = wired
    fake.refuseAddress = "It has to be an https address."
    with pytest.raises(BadAddress, match="https address"):
        LocalLink(RunningBackend(loop)).SaveAddress("http://manager.example.com/")
    with pytest.raises(LinkFailed):
        LocalLink(RunningBackend(None)).Status()


@pytest.mark.parametrize(("state", "remote", "expected"), [
    ("failed:badToken", False, "DuckDNS did not accept the token. Copy it again from www.duckdns.org."),
    ("failed:nameNotInAccount", False, "myname.duckdns.org is not in this account. Check the name."),
    ("failed:providerUnreachable", False, "Could not reach DuckDNS. Check this PC's internet connection."),
    ("failed:providerUnreachable", True, "Could not reach DuckDNS. Check the server's internet connection."),
    ("failed:acmeFailed", False, Strings.FAIL_ACME),
    ("failed:acmeUnreachable", False, Strings.FAIL_ACME),
    ("failed:portsBusy", False, Strings.FAIL_PORTS),
    ("done:port443Taken", False, Strings.NOTE_PORT_8443),
    ("done", False, ""),
])
def test_StepCodesBecomeTheirTexts(state: str, remote: bool, expected: str) -> None:
    step = Steps(account=state)[0]
    assert StepLine(step, Providers.DUCKDNS, "myname.duckdns.org", remote)[1] == expected


def test_TheCertificateStepAsksForPatienceWhileItRuns() -> None:
    step = Steps(certificate="running")[2]
    assert StepLine(step, Providers.MYADDR, "myname.myaddr.tools", False) == ("running", Strings.ROW_CERTIFICATE_WAIT)


def test_NamesGetTheirServicesDomain() -> None:
    assert Providers.DUCKDNS.FullName(" MyName ") == "myname.duckdns.org"
    assert Providers.DUCKDNS.FullName("myname.duckdns.org") == "myname.duckdns.org"
    assert Providers.RebindDomain("myname.myaddr.tools", Providers.MYADDR) == "myaddr.tools"
    assert Providers.DYNU.FullName("myname.freeddns.org") == "myname.freeddns.org"
    assert Providers.RebindDomain("myname.freeddns.org", Providers.DYNU) == "freeddns.org"
    assert Providers.RebindDomain("myname.duckdns.org", Providers.DUCKDNS) == "duckdns.org"


@pytest.mark.parametrize(("typed", "address"), [
    (" https://manager.example.com ", "https://manager.example.com/"),
    ("HTTPS://manager.example.com:8443/manager//", "https://manager.example.com:8443/manager/"),
    ("http://manager.example.com", ""),
    ("manager.example.com", ""),
    ("https://", ""),
    ("https://manager.example.com/?a=1", ""),
])
def test_OnlyAnHttpsAddressIsTaken(typed: str, address: str) -> None:
    assert NetworkChecks.HttpsAddress(typed) == address


def test_TheProbeSocketFollowsTheAddress() -> None:
    assert NetworkChecks.ProbeSocketUrl("https://manager.example.com/") == "wss://manager.example.com/ws/probe"
    assert NetworkChecks.ProbeSocketUrl("https://example.com:8443/m/") == "wss://example.com:8443/m/ws/probe"


def test_PrivateAddressesAreTold() -> None:
    assert NetworkChecks.IsPrivate("192.168.2.40")
    assert not NetworkChecks.IsPrivate("93.184.215.14")
    assert not NetworkChecks.IsPrivate("")


def test_TheQrCodeIsBlackOnWhiteWithAQuietZone() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    from automaton_manager.desktop.phoneaccess.QrCode import MODULE_PIXELS, QUIET_ZONE_MODULES, QrPixmap

    _app = widgets.QApplication.instance() or widgets.QApplication([])
    image = QrPixmap(f"{FAKE_URL}api/phone-access/hello/nonce1").toImage()
    corner = (QUIET_ZONE_MODULES * MODULE_PIXELS) + 1
    assert image.width() == image.height()
    assert image.pixelColor(1, 1).name() == "#ffffff"
    # the finder pattern's dark corner sits just inside the quiet zone
    assert image.pixelColor(corner, corner).name() == "#000000"

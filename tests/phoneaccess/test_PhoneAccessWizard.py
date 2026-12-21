"""The phone access wizard in the desktop window (Qt offscreen) against the fake service: where the manager runs,
finding, pairing and reaching another device, the own-address checks, the free-name setup with its rows and
problem pages, the phone page, the summary and turning it off. The network checks are swapped out; the window panel
is in test_PhoneAccessPanel.py."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from FakePhoneService import FAKE_LAN_IP, Steps
from PhoneWizardRig import (
    FAKE_AGENT_URL,
    FAKE_LAN_SERVER,
    FAKE_SERVER_IP,
    FakeRemote,
    Next,
    OpenRig,
    OpenWizard,
    PairAndConnect,
    Reach,
    WaitFor,
)

from automaton_manager.agent import Pairing
from automaton_manager.agent.AgentConfig import SERVER, STANDALONE, AgentConfig
from automaton_manager.desktop.phoneaccess import NetworkChecks, Strings, WizardFlow
from automaton_manager.desktop.phoneaccess.ServiceLink import LocalLink

ADDRESS = "https://manager.example.com/"


@pytest.fixture
def rig(tmp_path: Path, monkeypatch) -> Iterator[SimpleNamespace]:
    yield from OpenRig(tmp_path, monkeypatch)


def test_TheMenuOpensTheIntroAndAStandalonePcPicksThisPc(rig) -> None:
    wizard = OpenWizard(rig.window)
    assert wizard.current == "intro"
    assert not wizard.backButton.isVisible()
    Next(wizard)
    page = wizard.pages["where"]
    assert page.tiles.Choice() == "thisPc"
    assert not page.leavesServer.isVisible()


def test_APairedPcPicksTheOtherDeviceAndSwitchingBackStopsUsingIt(rig) -> None:
    PairAndConnect(rig.window)
    wizard = OpenWizard(rig.window)
    Next(wizard)
    page = wizard.pages["where"]
    assert page.tiles.Choice() == "otherDevice"
    page.tiles.tiles["thisPc"].click()
    assert page.leavesServer.isVisible()
    assert page.leavesServer.text() == "This PC will stop using the server at manager.example."
    Next(wizard)
    WaitFor(lambda: wizard.current == "hasAddress")
    assert AgentConfig.Load(rig.backend.dataDir).mode == STANDALONE
    assert not rig.window.remoteConnectAction.isChecked()
    assert isinstance(wizard.flow.link, LocalLink)


def test_ClickingATileMovesOnAndNextStaysShown(rig) -> None:
    wizard = Reach(rig, "hasAddress")
    assert wizard.nextButton.isVisible()
    wizard.pages["hasAddress"].tiles.tiles["no"].click()
    WaitFor(lambda: wizard.current == "service")
    assert wizard.nextButton.isVisible()


def test_ThisPcStartsTheLocalServerFirst(rig) -> None:
    rig.backend.running = False
    wizard = Reach(rig, "where")
    Next(wizard)
    WaitFor(lambda: wizard.current == "hasAddress")
    assert rig.backend.IsServing()


def _FindOnLan(monkeypatch, *answers: str | None) -> list[str | None]:
    """ManagerLink.FindServer answering `answers` in turn (the last one from then on); records nothing else."""
    from automaton_manager.desktop.window.connection import ManagerLink

    queue = list(answers)
    monkeypatch.setattr(ManagerLink, "FindServer", lambda: queue.pop(0) if (len(queue) > 1) else queue[0])
    return queue


def _PairsWith(monkeypatch) -> list[str]:
    asked: list[str] = []

    def Request(serverUrl, *_args):
        asked.append(serverUrl)
        return Pairing.PairResult(agentUrl=FAKE_AGENT_URL, agentToken="invented-paired-token")

    monkeypatch.setattr(Pairing, "RequestPairing", Request)
    return asked


def test_AnUnpairedDeviceIsFoundOnTheLanPairedAndTheWizardGoesOn(rig, monkeypatch) -> None:
    _FindOnLan(monkeypatch, FAKE_LAN_SERVER)
    asked = _PairsWith(monkeypatch)
    wizard = Reach(rig, "where")
    wizard.pages["where"].tiles.tiles["otherDevice"].click()
    WaitFor(lambda: wizard.current == "hasAddress")
    assert asked == [FAKE_LAN_SERVER]
    assert AgentConfig.Load(rig.backend.dataDir).mode == SERVER
    assert isinstance(wizard.flow.link, FakeRemote)
    assert wizard.flow.link.agentToken == "invented-paired-token"
    # the search page is not where Back goes
    assert wizard.history[-1] == "where"


def test_NothingFoundSaysSoAndIsSearchedAgain(rig, monkeypatch) -> None:
    from automaton_manager.desktop.window.connection import ManagerLink

    _FindOnLan(monkeypatch, None, FAKE_LAN_SERVER)
    _PairsWith(monkeypatch)
    wizard = Reach(rig, "where")
    wizard.pages["where"].tiles.tiles["otherDevice"].click()
    page = wizard.pages["find"]
    WaitFor(lambda: wizard.retryButton.isVisible())
    assert wizard.current == "find"
    assert page.state.text() == "No manager found on this network after 3 attempts."
    assert page.hint.text() == ManagerLink.NOT_FOUND_HINT
    assert wizard.retryButton.text() == "Try again"
    wizard.retryButton.click()
    WaitFor(lambda: wizard.current == "hasAddress")


def test_APairedServerThatDoesNotAnswerIsLookedForOnTheLan(rig, monkeypatch) -> None:
    PairAndConnect(rig.window)
    monkeypatch.setattr(WizardFlow, "Answers", lambda _url: False)
    _FindOnLan(monkeypatch, FAKE_LAN_SERVER)
    asked = _PairsWith(monkeypatch)
    wizard = Reach(rig, "where")
    Next(wizard)
    WaitFor(lambda: wizard.current == "hasAddress")
    assert asked == [FAKE_LAN_SERVER]


def test_AnAnsweringPairedServerGoesStraightOnWithThisPcsToken(rig) -> None:
    wizard = Reach(rig, "hasAddress", remote=True)
    assert isinstance(wizard.flow.link, FakeRemote)
    assert wizard.flow.link.agentToken == "invented-agent-token"
    assert wizard.flow.link.webUrl == "http://manager.example/"


def _PassChecks(monkeypatch, failing: str = "", problem: str = "") -> None:
    for name in ("CheckAnswers", "CheckCertificate", "CheckLiveUpdates"):
        monkeypatch.setattr(NetworkChecks, name, lambda _url, failed=(name == failing): problem if failed else "")
    monkeypatch.setattr(NetworkChecks, "CheckSameServer",
                        lambda _url, nonce: problem if (failing == "CheckSameServer") or (not nonce) else "")


def test_AnOwnAddressMustBeHttps(rig) -> None:
    wizard = Reach(rig, "address")
    page = wizard.pages["address"]
    page.field.setText("http://manager.example.com")
    Next(wizard)
    assert page.invalid.isVisible()
    assert page.invalid.text() == Strings.ADDRESS_NOT_HTTPS
    assert rig.service.saved == []


def test_AnOwnAddressThatPassesTheChecksIsSavedAndTheQrCodeFollows(rig, monkeypatch) -> None:
    _PassChecks(monkeypatch)
    wizard = Reach(rig, "address")
    wizard.pages["address"].field.setText(" https://manager.example.com ")
    Next(wizard)
    WaitFor(lambda: wizard.current == "phone")
    assert rig.service.saved == [ADDRESS]
    phone = wizard.pages["phone"]
    WaitFor(lambda: phone.qr.text != "")
    assert phone.qr.text == f"{ADDRESS}api/phone-access/hello/{rig.service.nonces[-1]}"
    assert phone.seen.text() == Strings.PHONE_WAITING
    rig.service.seen.add(rig.service.nonces[-1])
    WaitFor(lambda: phone.seen.text() == Strings.PHONE_CONNECTED)
    assert not wizard.cancelButton.isVisible()
    assert wizard.nextButton.text() == "Done"
    wizard.nextButton.click()
    WaitFor(lambda: rig.window._phoneWizard is None)


def test_AFailedCheckSaysWhyUnderItsRow(rig, monkeypatch) -> None:
    problem = Strings.FAIL_CERTIFICATE.format(reason="certificate has expired")
    _PassChecks(monkeypatch, failing="CheckCertificate", problem=problem)
    wizard = Reach(rig, "address")
    page = wizard.pages["address"]
    page.field.setText(ADDRESS)
    Next(wizard)
    WaitFor(lambda: page.checks.rows[1].state == "failed")
    assert page.checks.rows[1].sub.text() == "Its certificate is not valid: certificate has expired."
    assert [row.state for row in page.checks.rows] == ["done", "failed", "pending", "pending"]
    WaitFor(lambda: wizard.nextButton.text() == "Try again")
    assert rig.service.saved == []


def _FillCredentials(wizard, name: str = "myname") -> None:
    page = wizard.pages["credentials"]
    assert not wizard.nextButton.isEnabled()
    page.name.setText(name)
    assert not wizard.nextButton.isEnabled()
    page.token.setText("invented-token")
    Next(wizard)


def test_AFreeNameIsSetUpForThisPcAndEveryRowTicksOff(rig, monkeypatch) -> None:
    monkeypatch.setattr(WizardFlow, "NetworkProblem", lambda *_args: "")
    wizard = Reach(rig, "service")
    assert wizard.pages["service"].reach.text() == Strings.SERVICE_PRIVATE
    wizard.pages["service"].tiles.tiles["duckdns"].click()
    credentials = wizard.pages["credentials"]
    assert credentials.heading.text() == "Set up DuckDNS"
    assert credentials.suffix.text() == ".duckdns.org"
    _FillCredentials(wizard)
    setup = wizard.pages["setup"]
    WaitFor(lambda: setup.checks.AllDone())
    assert rig.service.started == [("duckdns", "myname.duckdns.org", "invented-token", "")]
    assert setup.checks.rows[1].title.text() == f"Point myname.duckdns.org at this PC ({FAKE_LAN_IP})"
    WaitFor(lambda: wizard.nextButton.isEnabled())
    assert not wizard.retryButton.isVisible()
    Next(wizard)
    WaitFor(lambda: wizard.current == "phone")


def test_ARefusedTokenFailsItsRowAndCanBeTriedAgain(rig, monkeypatch) -> None:
    monkeypatch.setattr(WizardFlow, "NetworkProblem", lambda *_args: "")
    rig.service.steps = Steps(account="failed:badToken", address="pending", certificate="pending", server="pending")
    wizard = Reach(rig, "service")
    assert wizard.pages["service"].tiles.Choice() == "myaddr"
    Next(wizard)
    page = wizard.pages["credentials"]
    assert (page.tokenCaption.text(), page.name.isVisible()) == ("Key", False)
    assert not wizard.nextButton.isEnabled()
    page.token.setText(" invented-key ")
    Next(wizard)
    setup = wizard.pages["setup"]
    WaitFor(lambda: setup.checks.rows[0].state == "failed")
    assert setup.checks.rows[0].sub.text() == "myaddr did not accept the key. Copy it again from www.myaddr.io."
    assert setup.checks.rows[1].title.text() == f"Point your name at this PC ({FAKE_LAN_IP})"
    WaitFor(lambda: wizard.retryButton.isVisible())
    assert not wizard.nextButton.isEnabled()
    rig.service.steps = Steps()
    rig.service.keyName = "myname.myaddr.tools"
    wizard.retryButton.click()
    WaitFor(lambda: setup.checks.AllDone())
    assert rig.service.started == [("myaddr", "", "invented-key", "")] * 2
    assert setup.checks.rows[1].title.text() == f"Point myname.myaddr.tools at this PC ({FAKE_LAN_IP})"


def test_ARouterBlockingTheNameGetsItsPageAndCanBeSkipped(rig, monkeypatch) -> None:
    monkeypatch.setattr(NetworkChecks, "NameResolvesTo", lambda _name, _ip: False)
    wizard = Reach(rig, "service")
    wizard.pages["service"].tiles.tiles["dynu"].click()
    assert wizard.pages["credentials"].tokenCaption.text() == "API key"
    assert not wizard.pages["credentials"].suffix.isVisible()
    _FillCredentials(wizard, "myname.freeddns.org")
    WaitFor(lambda: wizard.current == "router")
    router = wizard.pages["router"]
    assert router.fix.text() == ('In the router\'s settings, look for "DNS rebind protection" and add freeddns.org to '
                                 "its exceptions.")
    assert wizard.leftButton.text() == "Skip"
    wizard.leftButton.click()
    assert wizard.current == "phone"


def test_ARemoteServerIsPointedAtItsAddressAndItsClosedPortIsShown(rig, monkeypatch) -> None:
    reachable = [False]
    monkeypatch.setattr(NetworkChecks, "PortReachable", lambda _ip, _port, _name: reachable[-1])
    monkeypatch.setattr(NetworkChecks, "NameResolvesTo", lambda _name, _ip: True)
    wizard = Reach(rig, "service", remote=True)
    assert wizard.flow.targetIp == FAKE_SERVER_IP
    wizard.pages["service"].tiles.tiles["duckdns"].click()
    _FillCredentials(wizard)
    WaitFor(lambda: wizard.current == "portClosed")
    assert rig.service.started == [("duckdns", "myname.duckdns.org", "invented-token", FAKE_SERVER_IP)]
    assert wizard.pages["setup"].checks.rows[1].title.text() == (
        f"Point myname.duckdns.org at the server ({FAKE_SERVER_IP})")
    assert wizard.pages["portClosed"].text.text().startswith("The server is ready, but port 443 cannot be reached.")
    reachable.append(True)
    Next(wizard)
    WaitFor(lambda: wizard.current == "phone")


def test_TheSummaryTurnsALocalSetupOff(rig) -> None:
    rig.service.status.update(mode="ddns", url="https://myname.duckdns.org/", provider="duckdns",
                              name="myname.duckdns.org", certExpires="2027-03-14")
    rig.backend.Start()
    rig.window._RefreshPhonePanel(force=True)
    WaitFor(lambda: rig.window.phoneAccessState.get("url") == "https://myname.duckdns.org/")
    wizard = OpenWizard(rig.window)
    assert wizard.current == "summary"
    lines = [label.text() for label in wizard.pages["summary"].lines]
    assert lines[1:] == ["The certificate will renew on 2027-03-14"]
    assert (wizard.leftButton.text(), wizard.retryButton.text(), wizard.nextButton.text()) == (
        "Change", "Turn off", "Close")
    wizard.retryButton.click()
    WaitFor(lambda: rig.window._phoneWizard is None)
    assert rig.service.turnedOff == 1


def test_ARemoteSetupIsTurnedOffWithThisPcsToken(rig) -> None:
    PairAndConnect(rig.window)
    rig.health["phoneAccess"] = {"url": ADDRESS, "certExpires": "", "renewError": False}
    rig.window._RefreshPhonePanel(force=True)
    WaitFor(lambda: rig.window.phoneAccessState.get("url") == ADDRESS)
    wizard = OpenWizard(rig.window)
    assert [label.text() for label in wizard.pages["summary"].lines][1] == ""
    wizard.retryButton.click()
    WaitFor(lambda: rig.window._phoneWizard is None)
    assert rig.service.turnedOff == 1


def test_ChangeGoesBackToWhere(rig) -> None:
    rig.service.status.update(mode="address", url=ADDRESS)
    rig.backend.Start()
    rig.window._RefreshPhonePanel(force=True)
    WaitFor(lambda: rig.window.phoneAccessState.get("url") == ADDRESS)
    wizard = OpenWizard(rig.window)
    wizard.leftButton.click()
    assert wizard.current == "where"

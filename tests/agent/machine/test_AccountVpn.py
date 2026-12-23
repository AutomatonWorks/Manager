import subprocess
import time

import pytest

from automaton_manager.agent.machine import AccountVpn as module
from automaton_manager.agent.machine.AccountVpn import AccountGame, AccountVpn

ROUTES = {"Fake-Automaton": {"1": "Prado", "2": "Prado", "3": "Bairro"}, "Other-Automaton": {"1": "Prado"}}
CLOSED = AccountGame(lambda: False, lambda: "")


class OpenGame:
    def __init__(self, survives: str = "") -> None:
        self.isOpen = True
        self.survives = survives

    def Close(self) -> str:
        self.isOpen = bool(self.survives)
        return self.survives

    def AsGame(self) -> AccountGame:
        return AccountGame(lambda: self.isOpen, self.Close)


@pytest.fixture(autouse=True)
def online(monkeypatch):
    """What each connection check answers; True once the list is empty."""
    answers = []
    monkeypatch.setattr(module, "CHECK_SECONDS", 0)
    monkeypatch.setattr(module, "SETTLE_SECONDS", 0.3)
    monkeypatch.setattr(AccountVpn.__init__, "__defaults__",
                        (None, module.RunCli, lambda: answers.pop(0) if answers else True))
    return answers


class FakeWindscribe:
    def __init__(self, connection: str = "Disconnected", fails: bool = False) -> None:
        self.connection = connection
        self.fails = fails
        self.switches = []

    def __call__(self, *args):
        if args == ("status",):
            return 0, f"Login:       Logged in\nConnection:  {self.connection}\nFirewall:    Off"
        self.switches.append(args)
        if self.fails:
            return 1, "Error: no network"
        self.connection = f"Connected to {args[1]}" if (args[0] == "connect") else "Disconnected"
        return 0, ""


def test_AltsShareOneConnectionAndTheMainAccountGetsThePcsOwn():
    windscribe = FakeWindscribe()
    vpn = AccountVpn(ROUTES, windscribe)
    assert [vpn.SwitchFor("Fake-Automaton", slot, CLOSED) for slot in ("1", "2", "3", "0")] == [""] * 4
    assert windscribe.switches == [("connect", "Prado"), ("connect", "Bairro"), ("disconnect",)]


def test_ASwitchWaitsUntilTheConnectionHoldsWithoutADrop(online):
    online += [False, True, True, True, False]
    checks = []
    vpn = AccountVpn(ROUTES, FakeWindscribe(), lambda: checks.append(1) or (online.pop(0) if online else True))
    assert vpn.SwitchFor("Fake-Automaton", "1", CLOSED) == ""
    assert len(checks) == 5 + module.STEADY_CHECKS
    vpn.SwitchFor("Fake-Automaton", "2", CLOSED)
    assert len(checks) == 5 + module.STEADY_CHECKS


def test_AConnectionThatNeverSettlesIsAFailureEachTime():
    windscribe = FakeWindscribe()
    vpn = AccountVpn(ROUTES, windscribe, lambda: False)
    assert [("settle" in vpn.SwitchFor("Fake-Automaton", slot, CLOSED)) for slot in ("1", "2")] == [True, True]
    assert windscribe.switches == [("connect", "Prado")]


def test_AConnectionLostOnTheWayIsMadeAgain():
    windscribe = FakeWindscribe()
    vpn = AccountVpn(ROUTES, windscribe)
    vpn.SwitchFor("Fake-Automaton", "1", CLOSED)
    windscribe.connection = "Disconnected"
    vpn.SwitchFor("Fake-Automaton", "2", CLOSED)
    assert windscribe.switches == [("connect", "Prado")] * 2


def test_TheMainAccountNeverGoesThroughAVpnTheUserLeftOn():
    windscribe = FakeWindscribe("Connected to Tokyo")
    AccountVpn(ROUTES, windscribe).SwitchFor("Fake-Automaton", "0", CLOSED)
    assert windscribe.switches == [("disconnect",)]


@pytest.mark.parametrize(("slots", "switches"), [(("1",), [("connect", "Prado"), ("disconnect",)]), (("0",), [])])
def test_TheEndOfARunOnlyUndoesItsOwnConnection(slots, switches):
    windscribe = FakeWindscribe()
    vpn = AccountVpn(ROUTES, windscribe)
    for slot in slots:
        vpn.SwitchFor("Fake-Automaton", slot, CLOSED)
    vpn.Release()
    assert windscribe.switches == switches


def test_AFailedConnectionSaysSo():
    assert AccountVpn(ROUTES, FakeWindscribe(fails=True)).SwitchFor("Fake-Automaton", "1", CLOSED) == "the VPN could not connect to Prado"


def test_AHungWindscribeIsAFailureNotACrash():
    def _Hangs(*args):
        raise subprocess.TimeoutExpired("windscribe-cli", 60)

    assert "could not connect" in AccountVpn(ROUTES, _Hangs).SwitchFor("Fake-Automaton", "1", CLOSED)


@pytest.mark.parametrize("routes", [None, {}, [], "Madrid", {"Fake-Automaton": "Madrid"}])
def test_WithoutRoutesNothingIsCovered(routes):
    vpn = AccountVpn(routes, FakeWindscribe())
    assert not vpn.Covers("Fake-Automaton")
    vpn.Release()


def test_ALocationIsNeverReadAsAFlag():
    windscribe = FakeWindscribe()
    AccountVpn({"Fake-Automaton": {"1": "-n"}}, windscribe).SwitchFor("Fake-Automaton", "1", CLOSED)
    assert windscribe.switches == []


def test_TheVpnOutlivesTheRunWhileAnAltIsLoggedIn(monkeypatch):
    monkeypatch.setattr(module, "CLOSED_CHECK_SECONDS", 0.01)
    windscribe, game = FakeWindscribe(), OpenGame()
    vpn = AccountVpn(ROUTES, windscribe)
    vpn.SwitchFor("Fake-Automaton", "1", game.AsGame())
    vpn.Release()
    time.sleep(0.1)
    assert windscribe.switches == [("connect", "Prado")]
    game.isOpen = False
    deadline = time.monotonic() + 5
    while (len(windscribe.switches) < 2) and (time.monotonic() < deadline):
        time.sleep(0.01)
    assert windscribe.switches == [("connect", "Prado"), ("disconnect",)]


def test_ANewRunTakesOverAVpnThatWaitsForItsGame(monkeypatch):
    monkeypatch.setattr(module, "CLOSED_CHECK_SECONDS", 0.01)
    windscribe, game = FakeWindscribe(), OpenGame()
    vpn = AccountVpn(ROUTES, windscribe)
    vpn.SwitchFor("Fake-Automaton", "1", game.AsGame())
    vpn.Release()
    vpn.SwitchFor("Fake-Automaton", "2", game.AsGame())
    game.isOpen = False
    time.sleep(0.1)
    assert windscribe.switches == [("connect", "Prado")]


@pytest.mark.parametrize(("slot", "staysOpen"), [("0", False), ("1", True)])
def test_AnotherGamesSwitchClosesTheGameOfAnAltItWouldCutOff(slot, staysOpen):
    game = OpenGame()
    vpn = AccountVpn(ROUTES, FakeWindscribe())
    vpn.SwitchFor("Fake-Automaton", "1", game.AsGame())
    assert vpn.SwitchFor("Other-Automaton", slot, CLOSED) == ""
    assert game.isOpen == staysOpen


def test_AGameThatWillNotCloseKeepsItsVpn():
    windscribe = FakeWindscribe()
    vpn = AccountVpn(ROUTES, windscribe)
    vpn.SwitchFor("Fake-Automaton", "1", OpenGame("still running").AsGame())
    assert "still running" in vpn.SwitchFor("Other-Automaton", "0", CLOSED)
    assert windscribe.switches == [("connect", "Prado")]

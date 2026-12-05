"""The inbound firewall rule is added once for this program, so a video call never stops on Windows' "allow access"
alert on the game PC. netsh is a fake: nothing touches the real firewall."""

from __future__ import annotations

import logging
import subprocess

import pytest

from automaton_manager.agent.windows import Firewall

PROGRAM = r"E:\Games\Manager\AutomatonManager.exe"


def _Result(code: int, out: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], code, stdout=out, stderr="")


@pytest.fixture(name="netsh")
def NetshFixture(monkeypatch):
    """Runs EnsureInboundRule with netsh giving `replies` in turn; the netsh calls made."""
    monkeypatch.setattr(Firewall.sys, "executable", PROGRAM)

    def Run(*replies: subprocess.CompletedProcess) -> list[tuple[str, ...]]:
        calls = []

        def Netsh(*args: str) -> subprocess.CompletedProcess:
            calls.append(args)
            return replies[len(calls) - 1]

        monkeypatch.setattr(Firewall, "_Netsh", Netsh)
        Firewall.EnsureInboundRule()
        return calls

    return Run


def test_NothingToDoWhenTheRuleNamesThisProgram(netsh):
    shown = f"Nombre de regla: {Firewall.RULE_NAME}\nPrograma: {PROGRAM.lower()}\n"
    assert [call[0] for call in netsh(_Result(0, shown))] == ["show"]


def test_AMissingRuleIsAddedForPrivateAndDomain(netsh):
    calls = netsh(_Result(1, "Ninguna regla coincide"), _Result(0))
    assert [call[0] for call in calls] == ["show", "add"]
    assert f"program={PROGRAM}" in calls[1]
    assert "dir=in" in calls[1]
    assert "profile=private,domain" in calls[1]


def test_ARuleForAnOldPathIsReplaced(netsh):
    shown = f"Rule Name: {Firewall.RULE_NAME}\nProgram: c:\\old\\automatonmanager.exe\n"
    assert [call[0] for call in netsh(_Result(0, shown), _Result(0), _Result(0))] == ["show", "delete", "add"]


def test_AFailedAddIsLogged(netsh, caplog):
    with caplog.at_level(logging.ERROR, logger="automaton_manager.agent"):
        netsh(_Result(1), _Result(1, "The requested operation requires elevation."))
    assert "requires elevation" in caplog.text


def test_OffWindowsNothingIsChecked(monkeypatch):
    started = []
    monkeypatch.setattr(Firewall.sys, "platform", "linux")
    monkeypatch.setattr(Firewall.threading, "Thread", lambda **kwargs: started.append(kwargs))
    Firewall.EnsureInBackground()
    assert started == []

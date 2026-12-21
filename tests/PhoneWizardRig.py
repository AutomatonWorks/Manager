"""The phone access tests' window rig: the desktop window on the fake backend, whose local server runs the fake
phone access service; the remote server is the same fake behind the remote link, its health a dict the test fills.
Nothing reaches the network: the LAN address, name lookups, the reachability check and health are swapped out."""

from __future__ import annotations

import os
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from FakeDesktop import FakeBackend
from FakePhoneService import FAKE_LAN_IP, FakePhoneService, ServiceLoop

from automaton_manager.agent.AgentConfig import AgentConfig
from automaton_manager.agent.machine import LanAddress
from automaton_manager.desktop.phoneaccess import NetworkChecks, WizardFlow
from automaton_manager.desktop.phoneaccess.ServiceLink import LocalLink

WAIT_SECONDS = 5
# invented values: never a real server, login or token
FAKE_AGENT_URL = "ws://manager.example/ws/agent"
FAKE_SERVER_IP = "192.168.2.12"
FAKE_LAN_SERVER = "http://lan-manager.example:8421"


class FakeRemote(LocalLink):
    """The remote link with the fake service behind it, keeping the token it was given."""

    remote = True
    serviceLoop: ServiceLoop | None = None

    def __init__(self, webUrl: str, agentToken: str) -> None:
        super().__init__(SimpleNamespace(RunningServer=FakeRemote.serviceLoop.Running))
        self.webUrl = webUrl
        self.agentToken = agentToken


def OpenRig(tmp_path: Path, monkeypatch) -> Iterator[SimpleNamespace]:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    from automaton_manager.desktop import Autostart
    from automaton_manager.desktop.LogBuffer import LogBuffer
    from automaton_manager.desktop.MainWindow import MainWindow
    from automaton_manager.desktop.window.connection import PhonePanel

    service = FakePhoneService()
    loop = ServiceLoop(service)
    health: dict = {"status": "ok"}
    FakeRemote.serviceLoop = loop
    monkeypatch.setattr(Autostart, "IsEnabled", lambda: False)
    monkeypatch.setattr(LanAddress, "LanIp", lambda: FAKE_LAN_IP)
    monkeypatch.setattr(NetworkChecks, "HostIpv4", lambda _host: FAKE_SERVER_IP)
    monkeypatch.setattr(WizardFlow, "Answers", lambda _url: True)
    monkeypatch.setattr(WizardFlow, "RemoteLink", FakeRemote)
    monkeypatch.setattr(PhonePanel, "FetchHealth", lambda _url: health)
    app = widgets.QApplication.instance() or widgets.QApplication([])
    backend = FakeBackend(tmp_path)
    backend.server = loop.Running()
    window = MainWindow(backend, LogBuffer())
    yield SimpleNamespace(window=window, backend=backend, service=service, health=health)
    if window._phoneWizard is not None:
        window._phoneWizard.reject()
    window.alive = False
    window.debugLogFile.Disable()
    window.deleteLater()
    app.processEvents()
    loop.Close()


def WaitFor(condition) -> None:
    from PySide6.QtWidgets import QApplication

    deadline = time.monotonic() + WAIT_SECONDS
    while (not condition()) and (time.monotonic() < deadline):
        QApplication.processEvents()
        time.sleep(0.01)
    assert condition()


def Next(wizard) -> None:
    WaitFor(lambda: wizard.nextButton.isVisible() and wizard.nextButton.isEnabled())
    wizard.nextButton.click()


def OpenWizard(window):
    from PySide6.QtGui import QAction

    next(action for action in window.findChildren(QAction) if action.text() == "Phone access wizard").trigger()
    return window._phoneWizard


def PairAndConnect(window) -> None:
    config = AgentConfig.Load(window.backend.dataDir)
    config.managerUrl = FAKE_AGENT_URL
    config.agentToken = "invented-agent-token"
    config.Save(window.backend.dataDir)
    window.remoteConnectAction.trigger()


def _ToHasAddress(rig, wizard, page: str, remote: bool) -> bool:
    """Drives the wizard from the intro; True once it stands on `page`."""
    if remote and (AgentConfig.Load(rig.backend.dataDir).managerUrl == ""):
        PairAndConnect(rig.window)
    Next(wizard)
    if page == "where":
        return True
    Next(wizard)
    WaitFor(lambda: wizard.current == "hasAddress")
    return page == "hasAddress"


def Reach(rig, page: str, remote: bool = False):
    """The wizard opened and driven to `page` (where, hasAddress, address or service)."""
    wizard = OpenWizard(rig.window)
    if _ToHasAddress(rig, wizard, page, remote):
        return wizard
    choice = "yes" if (page == "address") else "no"
    wizard.pages["hasAddress"].tiles.tiles[choice].click()
    WaitFor(lambda: wizard.current == page)
    return wizard

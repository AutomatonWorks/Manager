"""The wizard's decisions between pages: which server it drives (this PC's, started if needed, or the paired one,
found on the LAN and paired if needed), the address target for a free name, the desktop's network checks after the setup, and
turning phone access off. Mixed into Wizard.PhoneAccessWizard; the pages call these."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from PySide6.QtCore import QTimer

from automaton_manager.agent.AgentConfig import SERVER, AgentConfig
from automaton_manager.agent.machine import LanAddress
from automaton_manager.desktop.Backend import WebUrl
from automaton_manager.desktop.phoneaccess import NetworkChecks, Strings
from automaton_manager.desktop.phoneaccess.Providers import DUCKDNS, Provider
from automaton_manager.desktop.phoneaccess.RemoteLink import Answers, RemoteLink
from automaton_manager.desktop.phoneaccess.ServiceLink import LocalLink
from automaton_manager.desktop.window.connection.ManagerLink import IsPaired

LOCAL_START_SECONDS = 20
LOCAL_START_POLL_MS = 200


@dataclass
class FlowState:
    remote: bool = False
    # the service link (ServiceLink.LocalLink or RemoteLink.RemoteLink), set once the server is reached
    link: object | None = None
    # the paired server's dashboard, ending in "/"
    webUrl: str = ""
    provider: Provider = DUCKDNS
    name: str = ""
    token: str = ""
    # the address the free name points at: this PC's LAN IP, or the paired server's IPv4
    targetIp: str = ""
    # the service's last Status
    status: dict = field(default_factory=dict)
    url: str = ""


def NetworkProblem(remote: bool, name: str, ip: str, port: int) -> str:
    """The page to show for the first desktop-side check that fails, "" when all pass."""
    if remote and not NetworkChecks.PortReachable(ip, port, name):
        return "portClosed"
    if NetworkChecks.IsPrivate(ip) and not NetworkChecks.NameResolvesTo(name, ip):
        return "router"
    return ""


class WizardFlow:
    _startDeadline = 0.0

    def UseThisPc(self) -> None:
        self.flow.remote = False
        if not self.backend.IsServing():
            # the window's own Start server: it drops the remote link first, like the panel's button
            self.mainWindow._StartServer()
        self._startDeadline = time.monotonic() + LOCAL_START_SECONDS
        self.busy += 1
        self.SyncFooter()
        self._WaitForLocalServer()

    def _WaitForLocalServer(self) -> None:
        if self.closed:
            return
        if self.backend.RunningServer() is not None:
            self.busy -= 1
            self.flow.link = LocalLink(self.backend)
            self.GoTo("hasAddress")
            return
        if (not self.backend.IsServing()) or (time.monotonic() > self._startDeadline):
            self.busy -= 1
            self.pages["where"].ShowError(Strings.LOCAL_SERVER_FAILED)
            self.SyncFooter()
            return
        QTimer.singleShot(LOCAL_START_POLL_MS, self._WaitForLocalServer)

    def UseOtherDevice(self) -> None:
        self.flow.remote = True
        config = AgentConfig.Load(self.backend.dataDir)
        if not IsPaired(config):
            self.GoTo("find")
            return
        if config.mode != SERVER:
            # the window's own "Connect to remote server" tick: it stops the local server first
            self.mainWindow.remoteConnectVar.Set(True)
            self.mainWindow._ToggleRemoteConnect()
        self.CheckServer()

    def _PairedLink(self) -> RemoteLink:
        config = AgentConfig.Load(self.backend.dataDir)
        self.flow.webUrl = WebUrl(config.managerUrl)
        return RemoteLink(self.flow.webUrl, config.agentToken)

    def CheckServer(self) -> None:
        """The paired server answers: on to the address question; it does not: look for it on the LAN again."""
        link = self._PairedLink()

        def Done(answers, _error) -> None:
            if answers:
                self.flow.link = link
                self.GoTo("hasAddress")
            else:
                self.GoTo("find")

        self.Run(lambda: Answers(link.webUrl), Done)

    def PairWith(self, address: str) -> None:
        self.mainWindow._PairWithServer(fromToggle=False, address=address)

    def PairingEnded(self, paired: bool) -> None:
        if self.current != "find":
            return
        if not paired:
            self.pages["find"].Failed("")
            return
        self.flow.link = self._PairedLink()
        self.GoTo("hasAddress")

    def PickService(self) -> None:
        remote, host = self.flow.remote, NetworkChecks.Host(self.flow.webUrl)

        def Target() -> str:
            return NetworkChecks.HostIpv4(host) if remote else LanAddress.LanIp()

        def Done(ip, _error) -> None:
            self.flow.targetIp = ip or ""
            self.GoTo("service")

        self.Run(Target, Done)

    def SaveAddress(self, url: str, failed: Callable[[Exception], None]) -> None:
        link = self.flow.link

        def Work() -> dict:
            link.SaveAddress(url)
            return link.Status()

        def Done(status, error: Exception | None) -> None:
            if error is not None:
                failed(error)
                return
            self.flow.status = status
            self.flow.url = status.get("url", "") or url
            self.GoTo("phone")

        self.Run(Work, Done)

    def CheckNetwork(self) -> None:
        flow = self.flow
        name = flow.status.get("name", "") or flow.name
        ip = flow.status.get("ip", "") or flow.targetIp
        port = int(flow.status.get("port", 0) or 0)
        remote = flow.remote

        def Done(problem, error: Exception | None) -> None:
            problem = "router" if (error is not None) else problem
            self.pages["setup"].NetworkChecked(problem == "")
            if problem:
                self.GoTo(problem)
            elif self.current != "setup":
                self.GoTo("phone")

        self.Run(lambda: NetworkProblem(remote, name, ip, port), Done)

    def TurnOff(self) -> None:
        self.flow.remote = bool(self.state.get("remote"))
        link = self._PairedLink() if self.flow.remote else LocalLink(self.backend)
        self.flow.link = link

        def Done(_result, error: Exception | None) -> None:
            if error is None:
                self.accept()
                return
            self.pages["summary"].ShowError(str(error))

        self.Run(link.TurnOff, Done)

    def Finish(self) -> None:
        self.accept()

"""The local web server toggle (standalone hosting) and the side panel that reflects local-vs-remote server state
(Ultra's gui/mixins/server.py). The local server is the Backend in standalone mode: the manager on this PC with this
PC's agent as its only client."""

from __future__ import annotations

import logging
import webbrowser

from PySide6.QtWidgets import QMessageBox

from automaton_manager.agent.AgentConfig import STANDALONE
from automaton_manager.desktop.framework.Theme import Repolish
from automaton_manager.server.ServerConfig import DEFAULT_PORT, ServerConfig
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

log = logging.getLogger("automaton_manager.desktop")


def PortOrDefault(text: str) -> int:
    try:
        return int(text.strip())
    except ValueError:
        return DEFAULT_PORT


class ServerMixin:
    def _ToggleServerAutostart(self) -> None:
        if self.serverAutostartVar.Get() and self.remoteConnectVar.Get():
            self.remoteConnectVar.Set(False)
            self._DisconnectManager()
        self._SaveUiState()
        state = "will" if self.serverAutostartVar.Get() else "won't"
        log.info("Local server %s start with the app.", state, extra=SHOWN_IN_WINDOW)

    def _ToggleServer(self) -> None:
        if self.backend.IsServing():
            self._StopServer()
        else:
            self._StartServer()

    def _StartServer(self) -> None:
        """Standalone: host a manager server on this box and connect this machine to it as its sole client. The
        local web UI is then the identical manager dashboard, driven by the real manager<->client protocol."""
        if self.remoteConnectVar.Get():
            self.remoteConnectVar.Set(False)
            self._DisconnectManager()
        port = PortOrDefault(self.webPort.text())
        try:
            serverConfig = ServerConfig.Load(self.backend.dataDir)
            serverConfig.port = port
            serverConfig.Save(self.backend.dataDir)
            self._SaveMode(STANDALONE)
            self.backend.Start()
        except Exception as error:
            QMessageBox.critical(self, "Web server", str(error))
            return
        self._SyncServerPanel()
        self._UpdateTrayMenu()
        log.info("Local manager listening on %s", self.backend.DashboardUrl(), extra=SHOWN_IN_WINDOW)

    def _StopServer(self) -> None:
        self.backend.Stop()
        self._SyncServerPanel()
        self._UpdateTrayMenu()
        log.info("Local manager stopped.", extra=SHOWN_IN_WINDOW)

    def _SyncServerPanel(self) -> None:
        """Context-aware: local server controls (port/start/stop/restart) when hosting locally, or just a link to
        whichever remote manager we're pointed at otherwise. Never both: the two modes are mutually exclusive, so
        there's only ever one link/status to show."""
        serving = self.backend.IsServing()
        self._shownServing = serving
        remote = (not serving) and self.remoteConnectVar.Get()
        self.webTitle.setText("Remote server" if remote else "Local server")
        self.webPort.setVisible(not remote)
        self.webToggle.setVisible(not remote)
        self.webRestart.setVisible(not remote)
        self.webFind.setVisible(remote and not self.backend.IsConnected())
        self.webToggle.setText("Stop server" if serving else "Start server")
        self.webRestart.setEnabled(serving)
        self.webLocalLabel.hide()
        self.webStatusLocal.hide()
        if serving:
            self._ShowStatus(self.backend.DashboardUrl(), link=True)
        elif remote:
            self._ShowRemoteStatus()
        else:
            self._ShowStatus("stopped", link=False)

    def _ShowRemoteStatus(self) -> None:
        url = self.backend.DashboardUrl()
        if self.backend.IsConnected() and url:
            self._ShowStatus(url, link=True)
        else:
            self._ShowStatus(f"connecting to {url}..." if url else "searching...", link=False)

    def _ShowStatus(self, text: str, link: bool) -> None:
        self.webStatus.setText(text)
        self.webStatus.setObjectName("link" if link else "dim")
        Repolish(self.webStatus)

    def _OpenServerUrl(self, _event=None) -> None:
        url = self.webStatus.text()
        if url.startswith("http"):
            webbrowser.open(url)

    def _OpenServerUrlLocal(self, _event=None) -> None:
        url = self.webStatusLocal.text()
        if url.startswith("http"):
            webbrowser.open(url)

    def _RestartServer(self) -> None:
        self._StopServer()
        self._StartServer()

    def _WatchServer(self) -> None:
        """Ultra's server start answered with its error at once; the Backend's server starts in its thread, so a
        failure (or any stop not asked for here) is noticed from the refresh timer."""
        serving = self.backend.IsServing()
        if serving == self._shownServing:
            return
        self._SyncServerPanel()
        self._UpdateTrayMenu()
        if (not serving) and self.backend.problem:
            QMessageBox.critical(self, "Web server", self.backend.problem)

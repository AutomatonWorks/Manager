"""The link to a remote server (Ultra's gui/mixins/manager_link.py): the "Connect to remote server" toggle, PIN
pairing, and watching the link come and go. The agent itself runs in the Backend (agent.json mode "server");
Ultra's LAN discovery ("Find server") is gone: it handed the agent token to anyone on the network who asked."""

from __future__ import annotations

import logging

from PySide6.QtWidgets import QMessageBox

from automaton_manager.agent.AgentConfig import SERVER, STANDALONE, AgentConfig
from automaton_manager.desktop.Backend import WebUrl
from automaton_manager.desktop.window import ServerPairing

log = logging.getLogger("automaton_manager.desktop")


def IsPaired(config: AgentConfig) -> bool:
    return (config.managerUrl != "") and (config.agentToken != "")


class ManagerLinkMixin:
    def _ToggleRemoteConnect(self) -> None:
        if self.remoteConnectVar.Get():
            if self.serverAutostartVar.Get():
                self.serverAutostartVar.Set(False)
                self._SaveUiState()
            if self.backend.IsServing():
                self._StopServer()
            self._ConnectManager()
        else:
            self._DisconnectManager()
        self._SyncServerPanel()

    def _ConnectManager(self) -> None:
        config = AgentConfig.Load(self.backend.dataDir)
        if not IsPaired(config):
            self._PairWithServer(fromToggle=True)
            return
        config.mode = SERVER
        config.Save(self.backend.dataDir)
        self.backend.Restart()
        log.info("Connecting to manager at %s...", WebUrl(config.managerUrl))

    def _DisconnectManager(self) -> None:
        self.backend.Stop()
        self._SaveMode(STANDALONE)
        self._managerConnected = False
        log.info("Manager link disconnected.")
        # Ultra resynced from the agent's disconnect callback; the backend here has none
        self._SyncServerPanel()

    def _PairWithServer(self, fromToggle: bool) -> None:
        if self._pairing is not None:
            return
        config = AgentConfig.Load(self.backend.dataDir)
        current = WebUrl(config.managerUrl) if config.managerUrl else ""
        address = ServerPairing.AskServerAddress(self, current)
        if not address:
            self._PairingEnded(fromToggle, paired=False)
            return
        self._pairing = ServerPairing.PairingDialog(
            self, address, config.clientId, config.name,
            lambda result, error: self._OnPairingDone(result, error, fromToggle))
        self._pairing.Start()

    def _OnPairingDone(self, result, error: str, fromToggle: bool) -> None:
        self._pairing = None
        if not self.alive:
            return
        if error:
            QMessageBox.warning(self, ServerPairing.TITLE, error)
        if result is None:
            self._PairingEnded(fromToggle, paired=False)
            return
        if self.backend.IsServing():
            self._StopServer()
        config = AgentConfig.Load(self.backend.dataDir)
        config.mode = SERVER
        config.managerUrl = result.agentUrl
        config.agentToken = result.agentToken
        config.Save(self.backend.dataDir)
        self.remoteConnectVar.Set(True)
        self.serverAutostartVar.Set(False)
        self._SaveUiState()
        self.backend.Restart()
        log.info("Paired with %s, connecting...", WebUrl(result.agentUrl))
        self._PairingEnded(fromToggle, paired=True)

    def _PairingEnded(self, fromToggle: bool, paired: bool) -> None:
        # a "Connect to remote server" tick that ended unpaired is taken back, like Ultra's failed discovery
        if fromToggle and not paired:
            self.remoteConnectVar.Set(False)
        self._SyncServerPanel()

    def _WatchManagerLink(self) -> None:
        """Ultra's agent called back on every link change; the new one is polled from the refresh timer."""
        connected = self.backend.IsConnected()
        if connected == self._managerConnected:
            return
        self._managerConnected = connected
        log.info("Manager link %s.", "connected" if connected else "disconnected")
        self._SyncServerPanel()

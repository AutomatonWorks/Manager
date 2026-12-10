"""The link to a remote server (Ultra's gui/mixins/manager_link.py): the "Connect to remote server" toggle, LAN
discovery ("Find server"), PIN pairing, and watching the link come and go. The agent itself runs in the Backend
(agent.json mode "server"). Discovery only finds the server; joining it is the PIN pairing, where Ultra's discovery
handed out the token."""

from __future__ import annotations

import logging
import threading

from PySide6.QtWidgets import QMessageBox

from automaton_manager.agent.AgentConfig import SERVER, STANDALONE, AgentConfig
from automaton_manager.desktop.Backend import WebUrl
from automaton_manager.desktop.window import ServerPairing
from automaton_manager.shared import Discovery
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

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
            self._DiscoverAndConnectManager()
            return
        config.mode = SERVER
        config.Save(self.backend.dataDir)
        self.backend.Restart()
        log.info("Connecting to manager at %s...", WebUrl(config.managerUrl), extra=SHOWN_IN_WINDOW)

    def _DisconnectManager(self) -> None:
        self.backend.Stop()
        self._SaveMode(STANDALONE)
        self._managerConnected = False
        log.info("Manager link disconnected.", extra=SHOWN_IN_WINDOW)
        # Ultra resynced from the agent's disconnect callback; the backend here has none
        self._SyncServerPanel()

    def _DiscoverAndConnectManager(self) -> None:
        """Broadcasts a LAN probe for a manager and pairs with whichever one replies first."""
        log.info("Searching the LAN for a manager...", extra=SHOWN_IN_WINDOW)

        def Work() -> None:
            result = Discovery.Discover(timeout=3.0)
            self.mainThread.Soon(lambda: self._OnDiscoveryResult(result))

        threading.Thread(target=Work, daemon=True).start()

    def _OnDiscoveryResult(self, result: str | None) -> None:
        if not self.alive:
            return
        if not self.remoteConnectVar.Get():
            # unticked while the search was running
            return
        if not result:
            QMessageBox.information(self, "Manager link",
                                    "No manager found on this network.\n"
                                    "Make sure it's running and on the same LAN.")
            self._PairingEnded(fromToggle=True, paired=False)
            return
        log.info("Found a manager at %s, pairing...", result, extra=SHOWN_IN_WINDOW)
        self._PairWithServer(fromToggle=True, address=result)

    def _FindServer(self) -> None:
        """Manual re-discovery: the server we're pinned to may point at a dead address (its IP changed) and the agent
        has no automatic fallback for that, it just keeps retrying the stale one. 3 broadcast attempts, 5 s each,
        since a single probe can just miss the reply on a busy LAN."""
        self.webFind.setEnabled(False)
        self.webFind.setText("Searching...")
        log.info("Searching the LAN for a manager...", extra=SHOWN_IN_WINDOW)

        def Work() -> None:
            result = None
            for _attempt in range(3):
                result = Discovery.Discover(timeout=5.0)
                if result:
                    break
            self.mainThread.Soon(lambda: self._OnFindServerResult(result))

        threading.Thread(target=Work, daemon=True).start()

    def _OnFindServerResult(self, result: str | None) -> None:
        if not self.alive:
            return
        self.webFind.setEnabled(True)
        self.webFind.setText("Find server")
        if not result:
            QMessageBox.information(self, "Manager link",
                                    "No manager found on this network after 3 attempts.\n"
                                    "Make sure it's running and on the same LAN.")
            return
        log.info("Found a manager at %s, pairing...", result, extra=SHOWN_IN_WINDOW)
        self._PairWithServer(fromToggle=False, address=result)

    def _PairWithServer(self, fromToggle: bool, address: str = "") -> None:
        if self._pairing is not None:
            return
        config = AgentConfig.Load(self.backend.dataDir)
        if not address:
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
        log.info("Paired with %s, connecting...", WebUrl(result.agentUrl), extra=SHOWN_IN_WINDOW)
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
        log.info("Manager link %s.", "connected" if connected else "disconnected", extra=SHOWN_IN_WINDOW)
        self._SyncServerPanel()

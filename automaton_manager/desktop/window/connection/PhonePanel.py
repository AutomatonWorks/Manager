"""Phone access in the main window: "Phone access: Available / Not available" in the toolbar (a click opens the
wizard), the toolbar's "Set phone access" while it is off, and opening the wizard (desktop/phoneaccess). The
state comes from the local service's Status (standalone) or the remote server's open health route, fetched on a
worker thread from the refresh timer every few seconds."""

from __future__ import annotations

import logging
import threading
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from automaton_manager.agent.AgentConfig import SERVER, AgentConfig
from automaton_manager.desktop.Backend import WebUrl
from automaton_manager.desktop.framework.Theme import Repolish
from automaton_manager.desktop.phoneaccess import Strings
from automaton_manager.desktop.phoneaccess.NetworkChecks import Host
from automaton_manager.desktop.phoneaccess.RemoteLink import FetchHealth
from automaton_manager.desktop.phoneaccess.ServiceLink import LinkFailed, LocalLink
from automaton_manager.desktop.phoneaccess.Wizard import PhoneAccessWizard

PANEL_REFRESH_SECONDS = 5

log = logging.getLogger("automaton_manager.desktop")


def LocalState(status: dict) -> dict:
    mode = status.get("mode", "off")
    return {"url": status.get("url", "") if (mode != "off") else "", "mode": mode,
            "provider": status.get("provider", ""), "name": status.get("name", ""),
            "certExpires": status.get("certExpires", ""), "renewError": status.get("renewError", ""), "remote": False}


def RemoteState(health: dict) -> dict:
    phone = health.get("phoneAccess") or {}
    url = phone.get("url", "")
    mode = phone.get("mode", "off") if url else "off"
    return {"url": url, "mode": mode, "provider": phone.get("provider", ""), "name": Host(url) if url else "",
            "certExpires": phone.get("certExpires", ""),
            "renewError": "1" if phone.get("renewError") else "", "remote": True}


def FetchState(backend) -> dict:
    """Blocking, for a worker thread; LinkFailed or OSError when the server does not answer."""
    if backend.IsServing():
        return LocalState(LocalLink(backend).Status())
    config = AgentConfig.Load(backend.dataDir)
    if (config.mode == SERVER) and config.managerUrl:
        return RemoteState(FetchHealth(WebUrl(config.managerUrl)))
    return {}


class PhonePanelMixin:
    def _InitPhoneState(self) -> None:
        # the panel's last view of phone access (LocalState / RemoteState), handed to the wizard when it opens
        self.phoneAccessState: dict = {}
        self._phoneWizard: PhoneAccessWizard | None = None
        self._phoneFetching = False
        self._phoneFetchedAt = 0.0

    def _BuildPhoneStatus(self, toolbar: QHBoxLayout) -> None:
        self.phoneStatus = QWidget()
        self.phoneStatus.setCursor(Qt.CursorShape.PointingHandCursor)
        self.phoneStatus.mousePressEvent = lambda _event: self._OpenPhoneAccess()
        row = QHBoxLayout(self.phoneStatus)
        row.setContentsMargins(0, 0, 0, 0)
        title = QLabel(Strings.TITLE)
        title.setObjectName("dim")
        row.addWidget(title)
        self.phoneAvailable = QLabel(Strings.NOT_AVAILABLE)
        self.phoneAvailable.setObjectName("faint")
        row.addWidget(self.phoneAvailable)
        toolbar.addWidget(self.phoneStatus)

    def _RefreshPhonePanel(self, force: bool = False) -> None:
        if self._phoneFetching or not self.alive:
            return
        if (not force) and (time.monotonic() - self._phoneFetchedAt < PANEL_REFRESH_SECONDS):
            return
        self._phoneFetching = True
        self._phoneFetchedAt = time.monotonic()
        backend = self.backend

        def Work() -> None:
            try:
                state = FetchState(backend)
            except (LinkFailed, OSError) as error:
                log.debug("phone access state unavailable: %s", error)
                state = None
            self.mainThread.Soon(lambda: self._ShowPhoneAccess(state))

        threading.Thread(target=Work, name="phone-access-panel", daemon=True).start()

    def _ShowPhoneAccess(self, state: dict | None) -> None:
        """None: the server did not answer; the panel keeps what it showed."""
        self._phoneFetching = False
        if (state is None) or not self.alive:
            return
        self.phoneAccessState = state
        url = state.get("url", "")
        if url != self.backend.phoneAccessUrl:
            self.backend.phoneAccessUrl = url
            self._SyncServerPanel()
        self._PaintPhonePanel(state)

    def _PaintPhonePanel(self, state: dict) -> None:
        available = state.get("url", "") != ""
        self.phoneButton.setVisible(not available)
        self.phoneAvailable.setText(Strings.AVAILABLE if available else Strings.NOT_AVAILABLE)
        self.phoneAvailable.setObjectName("noteDone" if available else "faint")
        Repolish(self.phoneAvailable)

    def _OpenPhoneAccess(self) -> None:
        if self._phoneWizard is not None:
            self._phoneWizard.raise_()
            self._phoneWizard.activateWindow()
            return
        self._phoneWizard = PhoneAccessWizard(self, dict(self.phoneAccessState))
        self._phoneWizard.Start()

    def _PhoneWizardClosed(self) -> None:
        self._phoneWizard = None
        self._RefreshPhonePanel(force=True)

    def _PhoneAccessPairingEnded(self, paired: bool) -> None:
        if self._phoneWizard is not None:
            self._phoneWizard.PairingEnded(paired)

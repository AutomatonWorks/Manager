"""The window's update banner and the tray toast for a newer Automaton Manager (updates.ExeUpdater). Checks a few
seconds after start, then every CHECK_HOURS, on a worker thread, and again from About > Check for updates, which
answers in the window's log. Update downloads it; once downloaded the exe is
swapped and the app restarts into the new one (updates.ExeSwap), the same path the web card's Update takes."""

from __future__ import annotations

import logging
import threading
import webbrowser
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from automaton_manager import VERSION
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW
from automaton_manager.updates import ExeSwap
from automaton_manager.updates.ExeUpdater import CHECK_HOURS, DOWNLOADING, FAILED

FIRST_CHECK_MS = 10_000
TOAST_MS = 10_000

log = logging.getLogger("automaton_manager.desktop")


class UpdateBannerMixin:
    def _BuildUpdateBanner(self) -> QWidget:
        banner = QFrame()
        # the theme's panel look (framework/Theme.py), like the server panel
        banner.setObjectName("panel")
        layout = QHBoxLayout(banner)
        layout.setContentsMargins(12, 8, 12, 8)
        self.updateLabel = QLabel()
        self.updateLabel.setWordWrap(True)
        layout.addWidget(self.updateLabel, 1)
        self.updateNotesButton = QPushButton("What's new")
        self.updateNotesButton.clicked.connect(self._OpenReleaseNotes)
        layout.addWidget(self.updateNotesButton)
        self.updateButton = QPushButton("Update")
        self.updateButton.setObjectName("primary")
        self.updateButton.clicked.connect(self._InstallUpdate)
        layout.addWidget(self.updateButton)
        # lined up with the toolbar above and the panels below
        holder = QWidget()
        holderLayout = QHBoxLayout(holder)
        holderLayout.setContentsMargins(10, 4, 10, 4)
        holderLayout.addWidget(banner)
        holder.hide()
        self.updateBanner = holder
        self._toastedVersion = ""
        return holder

    def _StartUpdateChecks(self) -> None:
        updater = self.backend.updater
        if updater.exePath is None:
            return
        ExeSwap.RemoveOld(updater.exePath)
        updater.onReady = lambda downloaded: self.mainThread.Soon(lambda: self._FinishUpdate(downloaded))
        self._updateTimer = QTimer(self)
        self._updateTimer.timeout.connect(self._CheckForUpdate)
        self._updateTimer.start(CHECK_HOURS * 3600 * 1000)
        QTimer.singleShot(FIRST_CHECK_MS, self._CheckForUpdate)

    def _CheckForUpdate(self) -> None:
        threading.Thread(target=self.backend.updater.Check, name="manager-update-check", daemon=True).start()

    def _CheckForUpdateByHand(self) -> None:
        """About > Check for updates: the answer goes to the window's log, a newer release also to the banner."""
        self.checkUpdatesAction.setEnabled(False)
        self.checkUpdatesAction.setText("Checking for updates...")

        def Check() -> None:
            try:
                release = self.backend.updater.CheckOrRaise()
            except (OSError, ValueError) as error:
                message = f"Could not check for updates: {error}"
            else:
                if release is None:
                    message = f"Automaton Manager {VERSION} is the latest version."
                else:
                    message = f"Automaton Manager {release.version} is available."
            self.mainThread.Soon(lambda: self._FinishHandCheck(message))

        threading.Thread(target=Check, name="manager-update-check", daemon=True).start()

    def _FinishHandCheck(self, message: str) -> None:
        self.checkUpdatesAction.setText("Check for updates")
        self.checkUpdatesAction.setEnabled(True)
        log.info("%s", message, extra=SHOWN_IN_WINDOW)
        self._RefreshUpdateBanner()

    def _RefreshUpdateBanner(self) -> None:
        """Every Refresh tick: the banner follows the updater, whoever started the install."""
        release = self.backend.updater.Available()
        if release is None:
            self.updateBanner.hide()
            self._RefreshTrayUpdate("", "")
            return
        state, error = self.backend.updater.State()
        if state == DOWNLOADING:
            text = f"Updating Automaton Manager {release.version}."
        elif state == FAILED:
            text = f"Automaton Manager {release.version} could not be updated. {error}"
        else:
            text = f"Automaton Manager {release.version} is available."
        self.updateLabel.setText(text)
        self.updateButton.setEnabled(state != DOWNLOADING)
        self.updateButton.setText("Try again" if (state == FAILED) else "Update")
        self.updateBanner.show()
        self._RefreshTrayUpdate(release.version, state)
        self._ToastUpdate(release.version)

    def _RefreshTrayUpdate(self, version: str, state: str) -> None:
        """The tray menu's own Update item, so updating never needs the window open."""
        if self.tray is None:
            return
        if not version:
            self.trayUpdate.setVisible(False)
            return
        if state == DOWNLOADING:
            text = f"Updating to {version}"
        elif state == FAILED:
            text = f"Update to {version} failed, try again"
        else:
            text = f"Update to {version}"
        self.trayUpdate.setText(text)
        self.trayUpdate.setEnabled(state != DOWNLOADING)
        self.trayUpdate.setVisible(True)

    def _ToastUpdate(self, version: str) -> None:
        if (self.tray is None) or (version == self._toastedVersion):
            return
        self._toastedVersion = version
        self.tray.showMessage("Automaton Manager", f"Version {version} is available. Update it from the tray icon's menu.",
                              self.windowIcon(), TOAST_MS)

    def _OpenReleaseNotes(self) -> None:
        release = self.backend.updater.Available()
        if (release is not None) and release.pageUrl:
            webbrowser.open(release.pageUrl)

    def _InstallUpdate(self) -> None:
        reply = self.backend.updater.StartInstall()
        if not reply.get("ok"):
            log.warning("%s", reply.get("detail", "The update could not start."), extra=SHOWN_IN_WINDOW)

    def _FinishUpdate(self, downloaded: Path) -> None:
        updater = self.backend.updater
        try:
            ExeSwap.Swap(updater.exePath, downloaded)
            ExeSwap.Relaunch(updater.exePath, self.backend.dataDir, minimized=not self.isVisible())
        except OSError as error:
            downloaded.unlink(missing_ok=True)
            updater.Failed(f"Could not replace the app: {error}")
            return
        log.info("Restarting into the new version.", extra=SHOWN_IN_WINDOW)
        self._Quit()

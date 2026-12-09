"""System tray icon/menu, window minimize/restore/close, and the Start with Windows toggle (Ultra's
gui/mixins/tray.py). Ultra drew the tray with pystray; this package has no pystray, so it is Qt's own tray icon with
the same menu and Ultra's icon."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QEvent
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QStyle, QSystemTrayIcon

from automaton_manager import VERSION
from automaton_manager.desktop import Autostart
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

# Ultra's app icon; the exe embeds the same file
ICON_PATH = Path(__file__).resolve().parent.parent / "automaton_manager.ico"
# the tray menu keeps Windows' own look, like Ultra's pystray menu: the theme's menu rules only reach menus with a
# parent, and this undoes its app-wide text colour with the system palette's
TRAY_MENU_STYLE = "QMenu { color: palette(window-text); } QMenu::item:disabled { color: palette(placeholder-text); }"

log = logging.getLogger("automaton_manager.desktop")


class TrayMixin:
    def _InitTray(self) -> None:
        menu = QMenu()
        menu.setStyleSheet(TRAY_MENU_STYLE)
        menu.addAction("Open", self._Restore)
        # shown by _RefreshUpdateBanner while a newer version is out
        self.trayUpdate = menu.addAction("Update", self._InstallUpdate)
        self.trayUpdate.setVisible(False)
        menu.addSeparator()
        self.trayStartServer = menu.addAction("Start server", self._StartServer)
        self.trayRestartServer = menu.addAction("Restart server", self._RestartServer)
        self.trayStopServer = menu.addAction("Stop server", self._StopServer)
        menu.addSeparator()
        menu.addAction("Quit", self._Quit)
        # the tray keeps no reference of its own: losing this one empties the menu
        self.trayMenu = menu
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setToolTip(f"Automaton Manager v{VERSION}")
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._TrayActivated)
        self._UpdateTrayMenu()
        self.tray.show()

    @staticmethod
    def AppIcon() -> QIcon:
        if ICON_PATH.is_file():
            return QIcon(str(ICON_PATH))
        return QApplication.instance().style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)

    def _TrayActivated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        # pystray's default item (Open) ran on a click of the icon
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self._Restore()

    def _UpdateTrayMenu(self) -> None:
        if self.tray is None:
            return
        serving = self.backend.IsServing()
        self.trayStartServer.setEnabled(not serving)
        self.trayRestartServer.setEnabled(serving)
        self.trayStopServer.setEnabled(serving)

    def _Restore(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _OnMinimize(self, event) -> None:
        if (event.type() == QEvent.Type.WindowStateChange) and self.isMinimized():
            self.hide()

    def _OnClose(self) -> None:
        self.hide()

    def _Quit(self) -> None:
        # signalled first: any callback still in flight from a background thread (pairing, HoYoLAB login) checks
        # this and no-ops instead of touching a widget mid-teardown
        self.alive = False
        # window size and theme persist regardless
        self._SaveUiState()
        self.backend.Stop()
        if self.instanceListener is not None:
            self.instanceListener.Stop()
        if self.tray is not None:
            self.tray.hide()
        self.quitting = True
        self.close()
        # Qt only quits on its own when the last VISIBLE window closes; quitting from the tray closes a hidden one,
        # and the process lingered forever
        QApplication.quit()

    def _ToggleAutostart(self) -> None:
        if self.autostartVar.Get():
            error = Autostart.Enable()
            if not error:
                log.info("Autostart enabled (scheduled task at logon, elevated).", extra=SHOWN_IN_WINDOW)
            else:
                self.autostartVar.Set(False)
                QMessageBox.critical(self, "Autostart", f"Could not create the task:\n{error}")
        else:
            error = Autostart.Disable()
            if not error:
                log.info("Autostart disabled.", extra=SHOWN_IN_WINDOW)
            else:
                QMessageBox.critical(self, "Autostart", f"Could not delete the task:\n{error}")

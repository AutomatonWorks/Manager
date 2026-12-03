"""The desktop client: the tray icon and its menu, the small window and the backend behind them. Double-clicking
the icon shows the window; Quit is the only way out (closing the window hides it)."""

from __future__ import annotations

import logging
import webbrowser
from pathlib import Path

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QStyle, QSystemTrayIcon

from automaton_manager import VERSION
from automaton_manager.desktop import Autostart
from automaton_manager.desktop.Backend import Backend
from automaton_manager.desktop.LogBuffer import LogBuffer
from automaton_manager.desktop.MainWindow import MainWindow

log = logging.getLogger("automaton_manager.desktop")


class TrayApp:
    def __init__(self, app: QApplication, dataDir: Path, logBuffer: LogBuffer) -> None:
        self.app = app
        self.backend = Backend(dataDir)
        self.window = MainWindow(self.backend, logBuffer, self.OpenDashboard)
        self.tray = QSystemTrayIcon(app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon), app)
        self.tray.setToolTip(f"Automaton Manager v{VERSION}")
        self.tray.setContextMenu(self._BuildMenu())
        self.tray.activated.connect(self._Activated)

    def _BuildMenu(self) -> QMenu:
        menu = QMenu()
        menu.addAction("Open dashboard", self.OpenDashboard)
        menu.addAction("Show window", self.ShowWindow)
        menu.addSeparator()
        self.autostartAction = QAction("Start with Windows", menu, checkable=True)
        self.autostartAction.setChecked(Autostart.IsEnabled())
        self.autostartAction.toggled.connect(self.SetAutostart)
        menu.addAction(self.autostartAction)
        menu.addSeparator()
        menu.addAction("Quit", self.Quit)
        # the tray keeps no reference of its own: losing this one empties the menu
        self.menu = menu
        return menu

    def Start(self, minimized: bool) -> None:
        self.backend.Start()
        self.tray.show()
        if not minimized:
            self.ShowWindow()

    def _Activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.ShowWindow()

    def ShowWindow(self) -> None:
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def OpenDashboard(self) -> None:
        url = self.backend.DashboardUrl()
        if url == "":
            self.ShowWindow()
            return
        webbrowser.open(url)

    def SetAutostart(self, enabled: bool) -> None:
        problem = Autostart.Enable() if enabled else Autostart.Disable()
        if problem == "":
            return
        log.warning("start with Windows: %s", problem)
        QMessageBox.warning(self.window, "Start with Windows", problem)
        self.autostartAction.blockSignals(True)
        self.autostartAction.setChecked(Autostart.IsEnabled())
        self.autostartAction.blockSignals(False)

    def Quit(self) -> None:
        self.tray.hide()
        self.backend.Stop()
        self.app.quit()

"""Window chrome (Ultra's gui/mixins/layout.py): the menu bar, toolbar, the two main panels, and the modal-centering
helper every popup (pairing, HoYoLAB login) shares."""

from __future__ import annotations

import logging
import webbrowser

from PySide6.QtCore import Qt
from PySide6.QtGui import QActionGroup, QFont
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from automaton_manager import VERSION
from automaton_manager.agent.accounts.HoyolabAccounts import HoyolabAccounts
from automaton_manager.desktop import Autostart
from automaton_manager.desktop.framework import Icons
from automaton_manager.desktop.framework.Compat import BoolVar
from automaton_manager.desktop.framework.Theme import RepolishApp, StylesheetFor, TokensFor
from automaton_manager.desktop.hoyolab.AccountsMenu import AccountsMenu
from automaton_manager.desktop.LogBuffer import DEFAULT_LEVEL, LOG_LEVELS
from automaton_manager.desktop.phoneaccess import Strings as PhoneStrings
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

REPO_URL = "https://github.com/AutomatonWorks/Manager"
# the app lives for days in the tray
LOG_BOX_MAX_BLOCKS = 5000

log = logging.getLogger("automaton_manager.desktop")


class LayoutMixin:
    def _BuildMenubar(self) -> None:
        bar = self.menuBar()

        self.accountsMenu = AccountsMenu(self, HoyolabAccounts(self.backend.dataDir), bar.addMenu("Accounts"))

        self._BuildSettingsMenu(bar.addMenu("Settings"))

        aboutMenu = bar.addMenu("About")
        aboutMenu.addAction(f"Automaton Manager v{VERSION}").setEnabled(False)
        if self.backend.updater.exePath is not None:
            self.checkUpdatesAction = aboutMenu.addAction("Check for updates", self._CheckForUpdateByHand)
        aboutMenu.addSeparator()
        aboutMenu.addAction("GitHub repo", lambda: webbrowser.open(REPO_URL))

    def _BuildSettingsMenu(self, settingsMenu) -> None:
        self.autostartVar = BoolVar(Autostart.IsEnabled())
        winAutostartAction = settingsMenu.addAction("Start with Windows (in the tray)")
        winAutostartAction.setCheckable(True)
        winAutostartAction.toggled.connect(lambda _checked: self._ToggleAutostart())
        self.autostartVar.Bind(winAutostartAction)
        self.serverAutostartVar = BoolVar()
        self.serverAutostartAction = settingsMenu.addAction("Start local server at launch")
        self.serverAutostartAction.setCheckable(True)
        self.serverAutostartAction.toggled.connect(lambda _checked: self._ToggleServerAutostart())
        self.serverAutostartVar.Bind(self.serverAutostartAction)
        settingsMenu.addSeparator()
        # mutually exclusive with the local server above, hence its own group
        self.remoteConnectVar = BoolVar()
        self.remoteConnectAction = settingsMenu.addAction("Connect to remote server")
        self.remoteConnectAction.setCheckable(True)
        self.remoteConnectAction.toggled.connect(lambda _checked: self._ToggleRemoteConnect())
        self.remoteConnectVar.Bind(self.remoteConnectAction)
        settingsMenu.addAction(PhoneStrings.MENU_ENTRY, self._OpenPhoneAccess)
        settingsMenu.addSeparator()
        self._BuildLogLevelMenu(settingsMenu.addMenu("Log level"))
        self.debugLogVar = BoolVar()
        debugLogAction = settingsMenu.addAction("Write a debug log file")
        debugLogAction.setCheckable(True)
        debugLogAction.toggled.connect(lambda checked: self._SetDebugLog(checked))
        self.debugLogVar.Bind(debugLogAction)
        settingsMenu.addAction("Open config file", self._OpenConfigFile)

    def _BuildLogLevelMenu(self, menu) -> None:
        group = QActionGroup(menu)
        self.logLevelActions = {}
        for level, label in LOG_LEVELS.items():
            action = menu.addAction(label)
            action.setCheckable(True)
            group.addAction(action)
            action.triggered.connect(lambda _checked=False, chosen=level: self._SetLogLevel(chosen))
            self.logLevelActions[level] = action

    def _SetLogLevel(self, level: str, save: bool = True) -> None:
        level = level if (level in LOG_LEVELS) else DEFAULT_LEVEL
        self.logBuffer.SetShownLevel(level)
        self.logLevelActions[level].setChecked(True)
        if save:
            self._SaveUiState()

    def _SetDebugLog(self, enabled: bool, save: bool = True) -> None:
        self.debugLogVar.Set(enabled)
        if enabled and not self.debugLogFile.IsEnabled():
            self.debugLogFile.Enable()
            log.info("Writing the debug log to %s", self.debugLogFile.path, extra=SHOWN_IN_WINDOW)
        elif (not enabled) and self.debugLogFile.IsEnabled():
            log.info("Debug log file off.", extra=SHOWN_IN_WINDOW)
            self.debugLogFile.Disable()
        if save:
            self._SaveUiState()

    def _ApplyTheme(self, theme: str) -> None:
        """Same palette as the web dashboard's base.css, applied globally so every dialog (accounts picker, pairing,
        HoYoLAB login, QMessageBox) matches too, not just the main window."""
        self.theme = theme if (theme in ("dark", "light")) else "dark"
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(StylesheetFor(self.theme))
            RepolishApp(app)
        tokens = TokensFor(self.theme)
        icon = Icons.Sun if (self.theme == "light") else Icons.Moon
        self.themeButton.setIcon(icon(18, tokens["fg"]))
        self.themeButton.setToolTip("Switch to dark theme" if (self.theme == "light") else "Switch to light theme")

    def _ToggleTheme(self) -> None:
        self._ApplyTheme("light" if (self.theme == "dark") else "dark")
        # immediate, like a deliberate click deserves, not the debounce timer
        self._SaveUiState()
        # rows bake their log icon into a QIcon pixmap (QSS can't recolor an icon), so a toggle has to redraw it
        # explicitly
        color = TokensFor(self.theme)["dim"]
        for row in self.rows:
            row.RecolorIcons(color)

    def _BuildToolbar(self) -> None:
        bar = QWidget()
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(10, 10, 10, 4)
        title = QLabel("Automaton Manager")
        font = QFont()
        font.setPointSize(16)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)
        self.addButton = QPushButton("Add Automaton")
        self.addButton.setObjectName("primary")
        self.addButton.clicked.connect(self._AddAutomaton)
        layout.addWidget(self.addButton)
        self.accountButton = QPushButton("Add HoYoLAB account")
        self.accountButton.setObjectName("primary")
        self.accountButton.clicked.connect(self.accountsMenu.Login)
        layout.addWidget(self.accountButton)
        # until the first refresh knows better (PhonePanel)
        self.phoneButton = QPushButton(PhoneStrings.TOOLBAR_BUTTON)
        self.phoneButton.clicked.connect(self._OpenPhoneAccess)
        layout.addWidget(self.phoneButton)
        layout.addStretch(1)
        self._BuildPhoneStatus(layout)
        self.themeButton = QPushButton()
        self.themeButton.setObjectName("iconToggle")
        self.themeButton.setFixedSize(30, 30)
        self.themeButton.clicked.connect(self._ToggleTheme)
        layout.addWidget(self.themeButton)
        self._toolbarWidget = bar

    def _BuildCentralWidget(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._toolbarWidget)
        outer.addWidget(self._BuildUpdateBanner())

        panels = QWidget()
        grid = QGridLayout(panels)
        # automaton list
        grid.setColumnStretch(0, 3)
        # server / log
        grid.setColumnStretch(1, 2)
        outer.addWidget(panels, 1)

        self._BuildListPanel(grid)
        self._BuildSidePanel(grid)

    def _BuildListPanel(self, grid: QGridLayout) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        header = QLabel("Automatons")
        header.setStyleSheet("font-weight: bold; padding: 4px;")

        wrap = QWidget()
        wrapLayout = QVBoxLayout(wrap)
        wrapLayout.setContentsMargins(5, 5, 5, 5)
        wrapLayout.addWidget(header)
        wrapLayout.addWidget(scroll, 1)

        self.listFrame = QWidget()
        self._listLayout = QVBoxLayout(self.listFrame)
        self._listLayout.setContentsMargins(4, 4, 4, 4)
        # rows insert before this
        self._listLayout.addStretch(1)
        scroll.setWidget(self.listFrame)

        grid.addWidget(wrap, 0, 0)

    def _BuildSidePanel(self, grid: QGridLayout) -> None:
        side = QWidget()
        sideLayout = QVBoxLayout(side)
        sideLayout.setContentsMargins(5, 5, 10, 5)

        bold = QFont()
        bold.setBold(True)
        self._BuildServerPanel(sideLayout, bold)
        self._BuildLogBox(sideLayout)

        grid.addWidget(side, 0, 1)

    def _BuildServerPanel(self, sideLayout: QVBoxLayout, bold: QFont) -> None:
        web = QFrame()
        web.setObjectName("panel")
        webGrid = QGridLayout(web)
        self.webTitle = QLabel("Local server")
        self.webTitle.setFont(bold)
        webGrid.addWidget(self.webTitle, 0, 0)
        self.webStatus = QLabel("stopped")
        self.webStatus.setObjectName("dim")
        self.webStatus.mousePressEvent = self._OpenServerUrl
        webGrid.addWidget(self.webStatus, 0, 1)
        # Only shown while hosting locally: the LAN link above is what phones/other devices need, but a browser on
        # THIS pc gets a secure context (clipboard, push notifications) only via loopback/localhost, never a bare LAN
        # IP. The new system's standalone server listens on loopback only, so the pair stays hidden there.
        self.webLocalLabel = QLabel("This PC:")
        self.webLocalLabel.setObjectName("dim")
        webGrid.addWidget(self.webLocalLabel, 0, 2)
        self.webStatusLocal = QLabel("")
        self.webStatusLocal.setObjectName("link")
        self.webStatusLocal.setCursor(Qt.CursorShape.PointingHandCursor)
        self.webStatusLocal.mousePressEvent = self._OpenServerUrlLocal
        webGrid.addWidget(self.webStatusLocal, 0, 3)
        self.webLocalLabel.hide()
        self.webStatusLocal.hide()
        self.webFind = QPushButton("Find server")
        self.webFind.clicked.connect(self._FindServer)
        webGrid.addWidget(self.webFind, 0, 4)
        self.webFind.hide()
        self.webPort = QLineEdit("8420")
        self.webPort.setFixedWidth(70)
        webGrid.addWidget(self.webPort, 1, 0)
        self.webToggle = QPushButton("Start server")
        self.webToggle.clicked.connect(self._ToggleServer)
        webGrid.addWidget(self.webToggle, 1, 2)
        self.webRestart = QPushButton("Restart")
        self.webRestart.setEnabled(False)
        self.webRestart.clicked.connect(self._RestartServer)
        webGrid.addWidget(self.webRestart, 1, 3)
        sideLayout.addWidget(web)

    def _BuildLogBox(self, sideLayout: QVBoxLayout) -> None:
        self.logBox = QPlainTextEdit()
        self.logBox.setReadOnly(True)
        self.logBox.setMaximumBlockCount(LOG_BOX_MAX_BLOCKS)
        self.logBox.setFont(QFont("Consolas", 10))
        sideLayout.addWidget(self.logBox, 1)

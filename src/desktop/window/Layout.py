"""Window chrome (Ultra's gui/mixins/layout.py): the menu bar, toolbar, the two main panels, and the modal-centering
helper every popup (timeouts, pairing, HoYoLAB login) shares."""

from __future__ import annotations

import webbrowser

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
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
from automaton_manager.agent.HoyolabAccounts import HoyolabAccounts
from automaton_manager.desktop import Autostart
from automaton_manager.desktop.framework import Icons, Pending
from automaton_manager.desktop.framework.Compat import BoolVar, Dropdown
from automaton_manager.desktop.framework.Theme import RepolishApp, StylesheetFor, TokensFor
from automaton_manager.desktop.hoyolab.AccountsMenu import AccountsMenu
from automaton_manager.desktop.window.RunOptions import WhenDoneOptions

REPO_URL = "https://github.com/AutomatonWorks/Manager"
# the app lives for days in the tray
LOG_BOX_MAX_BLOCKS = 5000
TIMEOUTS_DIALOG_SIZE = (320, 190)


class LayoutMixin:
    def _BuildMenubar(self) -> None:
        bar = self.menuBar()

        scheduleMenu = bar.addMenu("Schedule")
        self.scheduleVar = BoolVar()
        scheduleMenu.aboutToShow.connect(lambda: self._RebuildScheduleMenu(scheduleMenu))

        self.accountsMenu = AccountsMenu(self, HoyolabAccounts(self.backend.dataDir), bar.addMenu("Accounts"))

        self._BuildSettingsMenu(bar.addMenu("Settings"))

        aboutMenu = bar.addMenu("About")
        aboutMenu.addAction(f"Automaton Manager v{VERSION}").setEnabled(False)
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
        settingsMenu.addAction("Pair with a server...", lambda: self._PairWithServer(fromToggle=False))
        settingsMenu.addSeparator()
        settingsMenu.addAction("Open config file", self._OpenConfigFile)
        settingsMenu.addAction("Timeouts...", self._OpenTimeoutsDialog)
        self._BuildTimeoutsDialog()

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
        # rows bake their up/down/document icons into QIcon pixmaps (QSS can't recolor an icon), so a toggle has to
        # redraw those three explicitly
        color = TokensFor(self.theme)["dim"]
        for row in self.rows:
            row.RecolorIcons(color)

    def _CenterOverApp(self, dialog, size=None) -> None:
        """Places a modal over the middle of the Automaton Manager window."""
        if size:
            dialog.resize(*size)
        # sizeHint()/geometry need the widget laid out at least once
        dialog.show()
        width = size[0] if size else dialog.width()
        height = size[1] if size else dialog.height()
        x = self.x() + max(0, (self.width() - width) // 2)
        y = self.y() + max(0, (self.height() - height) // 2)
        dialog.move(x, y)

    def _BuildTimeoutsDialog(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Timeouts")
        grid = QGridLayout(dialog)
        grid.setColumnStretch(1, 1)

        self.gTimeout = self._LabeledEntry(grid, 0, "Max wait per game (s)")
        note1 = QLabel("Counted from launch. If a game doesn't reach its end\n"
                       "screen within this many seconds, it's given up on.")
        note1.setObjectName("dim")
        grid.addWidget(note1, 1, 0, 1, 2)

        self.gStall = self._LabeledEntry(grid, 2, "Stall timeout (s)")
        note2 = QLabel("If a running game's log goes quiet for this long, it's\n"
                       "declared stuck: its on_finish action runs and the queue\n"
                       "halts. 0 disables the watchdog.")
        note2.setObjectName("dim")
        grid.addWidget(note2, 3, 0, 1, 2)
        for field in (self.gTimeout, self.gStall):
            Pending.MarkPending(field, Pending.TIMEOUTS)
        pending = QLabel(Pending.PendingText(Pending.TIMEOUTS))
        pending.setObjectName("dim")
        grid.addWidget(pending, 4, 0, 1, 2)

        closeButton = QPushButton("Close")
        closeButton.clicked.connect(dialog.close)
        grid.addWidget(closeButton, 5, 0, 1, 2)
        self.timeoutsDialog = dialog

    def _OpenTimeoutsDialog(self) -> None:
        self._CenterOverApp(self.timeoutsDialog, size=TIMEOUTS_DIALOG_SIZE)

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
        self.addButton = QPushButton("+ Add automaton")
        self.addButton.setObjectName("primary")
        self.addButton.clicked.connect(self._AddAutomaton)
        layout.addWidget(self.addButton)
        layout.addStretch(1)
        self.pathLabel = QLabel("")
        self.pathLabel.setObjectName("dim")
        layout.addWidget(self.pathLabel)
        self.autosaveLabel = QLabel("Auto-save on")
        self.autosaveLabel.setObjectName("dim")
        layout.addWidget(self.autosaveLabel)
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

        panels = QWidget()
        grid = QGridLayout(panels)
        # automaton list
        grid.setColumnStretch(0, 3)
        # settings / log
        grid.setColumnStretch(1, 2)
        outer.addWidget(panels, 1)

        self._BuildListPanel(grid)
        self._BuildSidePanel(grid)

    def _BuildListPanel(self, grid: QGridLayout) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        header = QLabel("Automatons (run top to bottom)")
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
        self._BuildSettingsPanel(sideLayout, bold)
        self._BuildRunBar(sideLayout)
        self._BuildServerPanel(sideLayout, bold)
        self._BuildLogBox(sideLayout)

        grid.addWidget(side, 0, 1)

    def _BuildSettingsPanel(self, sideLayout: QVBoxLayout, bold: QFont) -> None:
        settings = QFrame()
        settings.setObjectName("panel")
        settingsGrid = QGridLayout(settings)
        settingsGrid.setColumnStretch(1, 1)
        title = QLabel("Settings")
        title.setFont(bold)
        settingsGrid.addWidget(title, 0, 0, 1, 2)

        self.gWhenDone = self._LabeledDropdown(settingsGrid, 1, "When all games are done", WhenDoneOptions())
        Pending.MarkPending(self.gWhenDone, Pending.WHEN_DONE)
        sideLayout.addWidget(settings)

    def _BuildRunBar(self, sideLayout: QVBoxLayout) -> None:
        runBar = QWidget()
        runLayout = QHBoxLayout(runBar)
        runLayout.setContentsMargins(0, 6, 0, 6)
        self.runButton = QPushButton("RUN ALL")
        self.runButton.setObjectName("success")
        self.runButton.setFixedHeight(40)
        Pending.MarkPending(self.runButton, Pending.RUN_QUEUE)
        runLayout.addWidget(self.runButton)
        self.stopButton = QPushButton("STOP")
        self.stopButton.setObjectName("danger")
        self.stopButton.setFixedHeight(40)
        Pending.MarkPending(self.stopButton, Pending.RUN_QUEUE)
        runLayout.addWidget(self.stopButton)
        sideLayout.addWidget(runBar)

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

    @staticmethod
    def _LabeledEntry(grid: QGridLayout, row: int, label: str) -> QLineEdit:
        grid.addWidget(QLabel(label), row, 0)
        entry = QLineEdit()
        grid.addWidget(entry, row, 1)
        return entry

    @staticmethod
    def _LabeledDropdown(grid: QGridLayout, row: int, label: str, values: list[str]) -> Dropdown:
        grid.addWidget(QLabel(label), row, 0)
        dropdown = Dropdown()
        dropdown.addItems(values)
        dropdown.Set(values[0])
        grid.addWidget(dropdown, row, 1)
        return dropdown

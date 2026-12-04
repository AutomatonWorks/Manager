"""The desktop client's small window: how this PC connects (standalone or to a server), what the agent sees and
the local log. Everything else lives in the web dashboard. Closing the window hides it to the tray."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenuBar,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from automaton_manager import VERSION
from automaton_manager.agent.AgentConfig import SERVER, STANDALONE, AgentConfig
from automaton_manager.agent.HoyolabAccounts import HoyolabAccounts
from automaton_manager.desktop.Backend import Backend
from automaton_manager.desktop.hoyolab.AccountsMenu import AccountsMenu
from automaton_manager.desktop.LogBuffer import LogBuffer

REFRESH_MS = 1000
WINDOW_SIZE = (440, 580)


def AutomatonLine(entry: dict) -> str:
    manifest = entry.get("manifest")
    status = entry.get("status", {})
    if manifest is None:
        return f"{entry.get('id', '?')}: {status.get('problem', 'no manifest')}"
    state = status.get("state", "")
    return f"{manifest['app']} {manifest['appVersion']} (commons {manifest['commonsVersion']}): {state}"


class MainWindow(QWidget):
    def __init__(self, backend: Backend, logBuffer: LogBuffer, openDashboard: Callable[[], None]) -> None:
        super().__init__()
        self.backend = backend
        self.logBuffer = logBuffer
        self._shownLogCount = -1
        self.setWindowTitle(f"Automaton Manager v{VERSION}")
        self.resize(*WINDOW_SIZE)
        layout = QVBoxLayout(self)
        layout.setMenuBar(self._BuildMenuBar())
        layout.addWidget(self._BuildConnection(openDashboard))
        layout.addWidget(self._BuildAutomatons())
        layout.addWidget(self._BuildLog(), 1)
        self._LoadConnection()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.Refresh)
        self._timer.start(REFRESH_MS)
        self.Refresh()

    def _BuildMenuBar(self) -> QMenuBar:
        bar = QMenuBar(self)
        self.accountsMenu = AccountsMenu(self, HoyolabAccounts(self.backend.dataDir), bar.addMenu("Accounts"))
        return bar

    def _BuildConnection(self, openDashboard: Callable[[], None]) -> QGroupBox:
        box = QGroupBox("Connection")
        form = QFormLayout(box)
        self.standaloneOption = QRadioButton("Standalone (this PC hosts the manager)")
        self.serverOption = QRadioButton("Connect to a server")
        self.modes = QButtonGroup(box)
        self.modes.addButton(self.standaloneOption)
        self.modes.addButton(self.serverOption)
        form.addRow(self.standaloneOption)
        form.addRow(self.serverOption)
        self.urlField = QLineEdit()
        self.urlField.setPlaceholderText("wss://manager.example/ws/agent")
        self.tokenField = QLineEdit()
        self.tokenField.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Server address", self.urlField)
        form.addRow("Agent token", self.tokenField)
        self.serverOption.toggled.connect(self._ShowServerFields)
        buttons = QHBoxLayout()
        self.saveButton = QPushButton("Save and reconnect")
        self.saveButton.clicked.connect(self.SaveConnection)
        dashboardButton = QPushButton("Open dashboard")
        dashboardButton.clicked.connect(openDashboard)
        buttons.addWidget(self.saveButton)
        buttons.addWidget(dashboardButton)
        form.addRow(buttons)
        self.statusLabel = QLabel()
        form.addRow("Status", self.statusLabel)
        return box

    def _BuildAutomatons(self) -> QGroupBox:
        box = QGroupBox("Automatons on this PC")
        layout = QVBoxLayout(box)
        self.automatonsLabel = QLabel()
        self.automatonsLabel.setWordWrap(True)
        layout.addWidget(self.automatonsLabel)
        return box

    def _BuildLog(self) -> QGroupBox:
        box = QGroupBox("Log")
        layout = QVBoxLayout(box)
        self.logView = QPlainTextEdit()
        self.logView.setReadOnly(True)
        self.logView.setMaximumBlockCount(1000)
        layout.addWidget(self.logView)
        return box

    def _LoadConnection(self) -> None:
        config = AgentConfig.Load(self.backend.dataDir)
        (self.serverOption if (config.mode == SERVER) else self.standaloneOption).setChecked(True)
        self.urlField.setText(config.managerUrl)
        self.tokenField.setText(config.agentToken)
        self._ShowServerFields(config.mode == SERVER)

    def _ShowServerFields(self, server: bool) -> None:
        self.urlField.setEnabled(server)
        self.tokenField.setEnabled(server)

    def SaveConnection(self) -> None:
        config = AgentConfig.Load(self.backend.dataDir)
        config.mode = SERVER if self.serverOption.isChecked() else STANDALONE
        config.managerUrl = self.urlField.text().strip()
        config.agentToken = self.tokenField.text().strip()
        config.Save(self.backend.dataDir)
        self.backend.Restart()
        self.Refresh()

    def _StatusText(self) -> str:
        if self.backend.problem:
            return self.backend.problem
        return "Connected to the manager" if self.backend.IsConnected() else "Connecting..."

    def Refresh(self) -> None:
        self.statusLabel.setText(self._StatusText())
        lines = [AutomatonLine(entry) for entry in self.backend.Automatons()]
        self.automatonsLabel.setText("\n".join(lines) if lines else "None set up")
        if self.logBuffer.count != self._shownLogCount:
            self._shownLogCount = self.logBuffer.count
            self.logView.setPlainText("\n".join(self.logBuffer.Lines()))
            self.logView.verticalScrollBar().setValue(self.logView.verticalScrollBar().maximum())

    def closeEvent(self, event: QCloseEvent) -> None:
        event.ignore()
        self.hide()

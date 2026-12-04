"""One automaton row of the window's list (Ultra's gui/widgets.py AutomatonRow): enabled tick, name and status, the
finish action, timeout and launch mode, and the log, up, down and delete buttons. A row is one entry of agent.json's
`automatons`; its run options belong to the local run queue, which has no backend yet."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from automaton_manager.agent.AutomatonManifest import Manifest
from automaton_manager.desktop.framework import Icons, Pending
from automaton_manager.desktop.framework.Compat import Dropdown
from automaton_manager.desktop.window.RunOptions import FINISH_ACTIONS, FINISH_LABELS, ModeOptions

DEFAULT_ICON_COLOR = "#ecf0f5"


def EntryDataDir(entry: dict) -> Path:
    """An automaton's data folder: agent.json's dataDir, or the exe's folder when it is empty (LocalAutomatons)."""
    exe = Path(str(entry.get("exe", "")))
    return Path(str(entry["dataDir"])) if entry.get("dataDir") else exe.parent


class AutomatonRow(QFrame):
    def __init__(self, parent: QWidget, entry: dict, manifest: Manifest | None, onDelete: Callable,
                 onMove: Callable, iconColor: str = DEFAULT_ICON_COLOR) -> None:
        super().__init__(parent)
        self.setObjectName("panel")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._onDelete = onDelete
        self._onMove = onMove
        # the exe (and the name read from its manifest) are fixed once added
        self.entry = dict(entry)
        self.name = manifest.app if (manifest is not None) else Path(str(entry.get("exe", ""))).stem
        self._launchModes = [{"key": mode.key, "label": mode.label}
                             for mode in (manifest.launchModes if (manifest is not None) else ())]

        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 6, 8, 6)
        self.enabled = QCheckBox()
        self.enabled.setChecked(True)
        Pending.MarkPending(self.enabled, Pending.RUN_QUEUE)
        outer.addWidget(self.enabled, 0, Qt.AlignmentFlag.AlignTop)

        middle = QWidget()
        middleLayout = QVBoxLayout(middle)
        middleLayout.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(middle, 1)
        middleLayout.addWidget(self._BuildHeader())
        middleLayout.addWidget(self._BuildControls())

        # line 3: launch mode on its own row so long labels have room to breathe
        options, self._modeLabels, selected = ModeOptions(self._launchModes, "")
        self.launchMode = Dropdown()
        self.launchMode.addItems(options)
        self.launchMode.Set(selected)
        Pending.MarkPending(self.launchMode, Pending.RUN_QUEUE)
        middleLayout.addWidget(self.launchMode)

        outer.addWidget(self._BuildActions(iconColor), 0, Qt.AlignmentFlag.AlignTop)

    def _BuildHeader(self) -> QWidget:
        # line 1: name (bold) + the agent's status for it (grey) on one row
        header = QWidget()
        headerLayout = QHBoxLayout(header)
        headerLayout.setContentsMargins(0, 0, 0, 0)
        nameLabel = QLabel(self.name or "(unnamed)")
        bold = QFont()
        bold.setBold(True)
        bold.setPointSize(11)
        nameLabel.setFont(bold)
        headerLayout.addWidget(nameLabel)
        self.statusLabel = QLabel("   status unknown")
        self.statusLabel.setObjectName("dim")
        headerLayout.addWidget(self.statusLabel)
        headerLayout.addStretch(1)
        # only while the game is open without its automaton (started from HoYoPlay)
        self.missingLabel = QLabel("Automaton not running")
        self.missingLabel.setObjectName("warn")
        self.missingLabel.hide()
        headerLayout.addWidget(self.missingLabel)
        return header

    def _BuildControls(self) -> QWidget:
        # line 2: on_finish action + timeout
        controls = QWidget()
        controlsLayout = QHBoxLayout(controls)
        controlsLayout.setContentsMargins(0, 2, 0, 2)
        self.onFinish = Dropdown()
        self.onFinish.addItems([FINISH_LABELS[action] for action in FINISH_ACTIONS])
        self.onFinish.Set(FINISH_LABELS["none"])
        Pending.MarkPending(self.onFinish, Pending.RUN_QUEUE)
        controlsLayout.addWidget(self.onFinish)
        self.timeout = QLineEdit()
        self.timeout.setPlaceholderText("timeout")
        self.timeout.setFixedWidth(74)
        Pending.MarkPending(self.timeout, Pending.TIMEOUTS)
        controlsLayout.addWidget(self.timeout)
        self.startButton = QPushButton("Start automaton")
        Pending.MarkPending(self.startButton, Pending.PRESENCE)
        self.startButton.hide()
        controlsLayout.addWidget(self.startButton)
        controlsLayout.addStretch(1)
        return controls

    def _BuildActions(self, iconColor: str) -> QWidget:
        # compact action strip, pinned right
        actions = QWidget()
        actionsLayout = QHBoxLayout(actions)
        actionsLayout.setContentsMargins(0, 0, 0, 0)
        self.logButton = self._QuietButton(Icons.Document(color=iconColor), self._OpenLog)
        actionsLayout.addWidget(self.logButton)
        self.upButton = self._QuietButton(Icons.Up(color=iconColor), lambda: self._onMove(self, -1))
        actionsLayout.addWidget(self.upButton)
        self.downButton = self._QuietButton(Icons.Down(color=iconColor), lambda: self._onMove(self, 1))
        actionsLayout.addWidget(self.downButton)
        self.deleteButton = QPushButton(Icons.Trash(), "")
        self.deleteButton.setObjectName("danger")
        self.deleteButton.setFixedSize(30, 26)
        self.deleteButton.clicked.connect(lambda: self._onDelete(self))
        actionsLayout.addWidget(self.deleteButton)
        return actions

    @staticmethod
    def _QuietButton(icon, onClick: Callable) -> QPushButton:
        button = QPushButton(icon, "")
        button.setObjectName("quiet")
        button.setFixedSize(30, 26)
        button.clicked.connect(onClick)
        return button

    def SetStatus(self, text: str) -> None:
        self.statusLabel.setText("   " + text)

    def RecolorIcons(self, color: str) -> None:
        """A theme toggle needs these three baked-in QIcon pixmaps redrawn: the row's other colors all come from the
        objectName stylesheet and repolish handles those on their own."""
        self.logButton.setIcon(Icons.Document(color=color))
        self.upButton.setIcon(Icons.Up(color=color))
        self.downButton.setIcon(Icons.Down(color=color))

    def LogPath(self) -> Path:
        # commons' FileHelper.GetLogFileLocation(): logs\<App.name>.log in the data folder
        return EntryDataDir(self.entry) / "logs" / f"{self.name}.log"

    def _OpenLog(self) -> None:
        logPath = self.LogPath()
        if not logPath.is_file():
            QMessageBox.information(self, "Log file", f"No log file yet:\n{logPath}")
            return
        try:
            os.startfile(logPath)
        except OSError as error:
            QMessageBox.critical(self, "Log file", f"Could not open {logPath}:\n{error}")

    def ToEntry(self) -> dict:
        return dict(self.entry)

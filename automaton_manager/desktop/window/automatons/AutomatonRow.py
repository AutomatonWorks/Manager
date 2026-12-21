"""One automaton row of the window's list (Ultra's gui/widgets.py AutomatonRow, without its run options: running is the
dashboard's): name and status, Start automaton beside a game opened without it, and the log and delete buttons. A
row is one entry of agent.json's `automatons`."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from automaton_manager.agent.automatons.AutomatonManifest import Manifest
from automaton_manager.desktop.framework import Icons

DEFAULT_ICON_COLOR = "#ecf0f5"
# what agent.json keeps of a row; keys older versions wrote (the run options) are dropped on the next save
ENTRY_KEYS = ("exe", "dataDir")


def EntryDataDir(entry: dict) -> Path:
    """An automaton's data folder: agent.json's dataDir, or the exe's folder when it is empty (LocalAutomatons)."""
    exe = Path(str(entry.get("exe", "")))
    return Path(str(entry["dataDir"])) if entry.get("dataDir") else exe.parent


class AutomatonRow(QFrame):
    def __init__(self, parent: QWidget, entry: dict, manifest: Manifest | None, onDelete: Callable,
                 onStart: Callable, iconColor: str = DEFAULT_ICON_COLOR) -> None:
        super().__init__(parent)
        self.setObjectName("panel")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._onDelete = onDelete
        # the exe (and the name read from its manifest) are fixed once added
        self.entry = {key: entry[key] for key in ENTRY_KEYS if key in entry}
        self.name = manifest.app if (manifest is not None) else Path(str(entry.get("exe", ""))).stem

        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 6, 8, 6)
        middle = QWidget()
        middleLayout = QVBoxLayout(middle)
        middleLayout.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(middle, 1)
        middleLayout.addWidget(self._BuildHeader())
        middleLayout.addWidget(self._BuildControls(onStart))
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

    def _BuildControls(self, onStart: Callable) -> QWidget:
        controls = QWidget()
        controlsLayout = QHBoxLayout(controls)
        controlsLayout.setContentsMargins(0, 2, 0, 2)
        self.startButton = QPushButton("Start automaton")
        self.startButton.clicked.connect(lambda: onStart(self))
        self.startButton.hide()
        controlsLayout.addWidget(self.startButton)
        controlsLayout.addStretch(1)
        return controls

    def _BuildActions(self, iconColor: str) -> QWidget:
        # compact action strip, pinned right
        actions = QWidget()
        actionsLayout = QHBoxLayout(actions)
        actionsLayout.setContentsMargins(0, 0, 0, 0)
        self.logButton = QPushButton(Icons.Document(color=iconColor), "")
        self.logButton.setObjectName("quiet")
        self.logButton.setFixedSize(30, 26)
        self.logButton.clicked.connect(self._OpenLog)
        actionsLayout.addWidget(self.logButton)
        self.deleteButton = QPushButton(Icons.Trash(), "")
        self.deleteButton.setObjectName("danger")
        self.deleteButton.setFixedSize(30, 26)
        self.deleteButton.clicked.connect(lambda: self._onDelete(self))
        actionsLayout.addWidget(self.deleteButton)
        return actions

    def SetAutomatonMissing(self, missing: bool) -> None:
        self.missingLabel.setVisible(missing)
        self.startButton.setVisible(missing)

    def SetStatus(self, text: str) -> None:
        self.statusLabel.setText("   " + text)

    def RecolorIcons(self, color: str) -> None:
        """A theme toggle needs the log button's baked-in QIcon pixmap redrawn: the row's other colors all come from
        the objectName stylesheet and repolish handles those on their own."""
        self.logButton.setIcon(Icons.Document(color=color))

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

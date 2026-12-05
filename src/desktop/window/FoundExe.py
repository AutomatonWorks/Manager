"""What + Add automaton shows once the search ends: the exe found, the places it was found to pick one, or the offer
to browse for it. Paths are in a monospaced font and never wrapped: the dialog grows to fit them, and scrolls
sideways once they are wider than the screen."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

TITLE = "Add automaton"
MONO_FAMILY = "Consolas"
# room left around the dialog when a path is wider than the screen
SCREEN_MARGIN = 80
# the list is as tall as its rows up to this many, then scrolls; LIST_ROOM covers its padding and a sideways scrollbar
LIST_MAX_ROWS = 8
LIST_ROOM = 24


def MonoFont() -> QFont:
    font = QFont(MONO_FAMILY)
    font.setStyleHint(QFont.StyleHint.Monospace)
    return font


def _FitWidth(owner: QWidget, view: QAbstractScrollArea, contentWidth: int) -> bool:
    """Makes `view` as wide as its content, up to the screen; True when the content is wider and scrolls."""
    needed = contentWidth + (2 * view.frameWidth())
    width = min(needed, owner.screen().availableGeometry().width() - SCREEN_MARGIN)
    view.setMinimumWidth(width)
    return needed > width


class FoundExeDialog(QDialog):
    """One path: "Found <automaton> at" and the path. Several: a list of them to pick one."""

    def __init__(self, owner: QWidget, exeName: str, paths: list[Path]) -> None:
        super().__init__(owner)
        self.setWindowTitle(TITLE)
        automaton = Path(exeName).stem
        layout = QVBoxLayout(self)
        self.paths = [str(path) for path in paths]
        self.list: QListWidget | None = None
        if len(self.paths) == 1:
            layout.addWidget(QLabel(f"Found {automaton} at"))
            layout.addWidget(self._OnePath(owner, self.paths[0]))
        else:
            layout.addWidget(QLabel(f"Found {automaton} in several places"))
            layout.addWidget(self._PathList(owner))
        buttons = QDialogButtonBox()
        self.addButton = buttons.addButton("Add", QDialogButtonBox.ButtonRole.AcceptRole)
        self.addButton.setObjectName("primary")
        self.addButton.setDefault(True)
        self.cancelButton = buttons.addButton("Cancel", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _OnePath(self, owner: QWidget, path: str) -> QScrollArea:
        self.pathLabel = QLabel(path)
        self.pathLabel.setFont(MonoFont())
        self.pathLabel.setWordWrap(False)
        self.pathLabel.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        scroll = QScrollArea()
        self.pathScroll = scroll
        scroll.setWidget(self.pathLabel)
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        textSize = self.pathLabel.sizeHint()
        clipped = _FitWidth(owner, scroll, textSize.width())
        scrollbar = scroll.horizontalScrollBar().sizeHint().height() if clipped else 0
        scroll.setFixedHeight(textSize.height() + (2 * scroll.frameWidth()) + scrollbar)
        return scroll

    def _PathList(self, owner: QWidget) -> QListWidget:
        self.list = QListWidget()
        self.list.setFont(MonoFont())
        self.list.setWordWrap(False)
        self.list.addItems(self.paths)
        self.list.setCurrentRow(0)
        self.list.itemDoubleClicked.connect(lambda _item: self.accept())
        _FitWidth(owner, self.list, self.list.sizeHintForColumn(0) + self.list.verticalScrollBar().sizeHint().width())
        rows = min(len(self.paths), LIST_MAX_ROWS)
        self.list.setFixedHeight((self.list.sizeHintForRow(0) * rows) + (2 * self.list.frameWidth()) + LIST_ROOM)
        return self.list

    def Chosen(self) -> str:
        if self.list is None:
            return self.paths[0]
        return self.paths[max(0, self.list.currentRow())]


def ChooseFound(owner: QWidget, exeName: str, paths: list[Path]) -> str:
    """The exe to add, or "" when cancelled."""
    dialog = FoundExeDialog(owner, exeName, paths)
    try:
        return dialog.Chosen() if (dialog.exec() == QDialog.DialogCode.Accepted) else ""
    finally:
        dialog.deleteLater()


def BrowseBox(owner: QWidget, exeName: str) -> tuple[QMessageBox, QPushButton]:
    """The box and its Browse button; Cancel and Esc are the other way out."""
    box = QMessageBox(QMessageBox.Icon.Question, TITLE, f"{exeName} not found. Browse for it?", parent=owner)
    browseButton = box.addButton("Browse", QMessageBox.ButtonRole.AcceptRole)
    box.setEscapeButton(box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole))
    box.setDefaultButton(browseButton)
    return box, browseButton


def AskBrowse(owner: QWidget, exeName: str) -> bool:
    box, browseButton = BrowseBox(owner, exeName)
    try:
        box.exec()
        return box.clickedButton() is browseButton
    finally:
        box.deleteLater()

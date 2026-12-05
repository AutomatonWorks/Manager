"""The first step of + Add automaton: one big tile per game (the automaton's own app icon, bundled in desktop/assets)
and a last one to pick the exe by hand. Esc or closing the dialog picks nothing."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDialog, QHBoxLayout, QToolButton, QWidget

from automaton_manager.desktop import ExeSearch
from automaton_manager.desktop.framework import Icons

ASSETS = Path(__file__).resolve().parent.parent / "assets"
MANUAL = "Add manually"
ICON_SIDE = 64
TILE_SIZE = (150, 130)


def GameIconPath(game: str) -> Path:
    """Each automaton's app icon, named after its exe."""
    return ASSETS / f"{Path(ExeSearch.GAME_EXES[game]).stem}.ico"


class GamePickerDialog(QDialog):
    def __init__(self, owner: QWidget, iconColor: str) -> None:
        super().__init__(owner)
        self.setWindowTitle("Add automaton")
        self.choice = ""
        layout = QHBoxLayout(self)
        layout.setSpacing(12)
        self.tiles: list[QToolButton] = []
        for game in ExeSearch.GAME_EXES:
            self._AddTile(layout, game, QIcon(str(GameIconPath(game))))
        self._AddTile(layout, MANUAL, Icons.FolderSearch(ICON_SIDE, iconColor))

    def _AddTile(self, layout: QHBoxLayout, label: str, icon: QIcon) -> None:
        tile = QToolButton()
        tile.setObjectName("tile")
        tile.setText(label)
        tile.setIcon(icon)
        tile.setIconSize(QSize(ICON_SIDE, ICON_SIDE))
        tile.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        tile.setFixedSize(*TILE_SIZE)
        tile.setCursor(Qt.CursorShape.PointingHandCursor)
        tile.clicked.connect(lambda: self._Pick(label))
        layout.addWidget(tile)
        self.tiles.append(tile)

    def _Pick(self, label: str) -> None:
        self.choice = label
        self.accept()


def PickGame(owner: QWidget, iconColor: str) -> str:
    """A game from ExeSearch.GAME_EXES, MANUAL, or "" when cancelled."""
    dialog = GamePickerDialog(owner, iconColor)
    try:
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        return dialog.choice if accepted else ""
    finally:
        dialog.deleteLater()

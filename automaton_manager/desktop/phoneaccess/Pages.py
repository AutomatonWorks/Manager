"""What every wizard page is made of: the page itself (heading, text, and which footer buttons it wants), the choice
tiles, the numbered instruction list and the labelled fields."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from automaton_manager.desktop.phoneaccess import Strings

HEADING_POINT_SIZE = 12
TILE_HEIGHT = 84
# a tile with no line under its name (Yes / No) shows the name larger, centred
TILE_BARE_POINTS = 16
POLL_MS = 1000


def Link(url: str, text: str, tokens: dict) -> str:
    return f'<a href="{url}" style="color: {tokens["accent"]};">{text}</a>'


class Page(QWidget):
    # left behind for good once passed: Back never returns to it
    transient = False
    showBack = True
    showCancel = True
    leftText = ""
    retryText = ""
    nextText = Strings.NEXT

    def __init__(self, wizard) -> None:
        super().__init__()
        self.wizard = wizard
        self.tokens = wizard.tokens
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(20, 18, 20, 6)
        self.body.setSpacing(10)

    def Heading(self, text: str) -> QLabel:
        label = QLabel(text)
        font = QFont()
        font.setPointSize(HEADING_POINT_SIZE)
        font.setBold(True)
        label.setFont(font)
        label.setWordWrap(True)
        self.body.addWidget(label)
        return label

    def Text(self, text: str, objectName: str = "") -> QLabel:
        label = QLabel(text)
        label.setObjectName(objectName)
        label.setWordWrap(True)
        label.setOpenExternalLinks(True)
        self.body.addWidget(label)
        return label

    def Error(self) -> QLabel:
        label = self.Text("", "danger")
        label.hide()
        return label

    # the wizard asks these whenever it repaints the footer (SyncFooter)
    def CanNext(self) -> bool:
        return True

    def RetryShown(self) -> bool:
        return self.retryText != ""

    def Entered(self, forward: bool) -> None:
        pass

    def Left(self) -> None:
        pass

    def Next(self) -> None:
        pass

    def Retry(self) -> None:
        pass

    def LeftButton(self) -> None:
        pass


class Tile(QToolButton):
    """A choice: its name in bold and a dim line under it; checked when picked (Theme's #tile:checked)."""

    def __init__(self, title: str, sub: str, bare: bool) -> None:
        super().__init__()
        self.setObjectName("tile")
        self.setCheckable(True)
        # the row's width is shared evenly between the tiles
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(TILE_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        name = QLabel(title)
        name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        font = QFont()
        font.setBold(True)
        if bare:
            # a bare answer (Yes / No) fills its tile instead of sitting in a corner
            font.setPointSize(TILE_BARE_POINTS)
            name.setFont(font)
            layout.addWidget(name, 1, Qt.AlignmentFlag.AlignCenter)
            return
        name.setFont(font)
        layout.addWidget(name)
        line = QLabel(sub)
        line.setObjectName("dim")
        line.setWordWrap(True)
        line.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(line, 1, Qt.AlignmentFlag.AlignTop)


class TilePicker(QWidget):
    def __init__(self, choices: list[tuple[str, str, str]], picked: Callable[[str], None],
                 clicked: Callable[[], None]) -> None:
        """`choices`: (key, title, sub). `picked` on every change, `clicked` only after a click (the page moves on)."""
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 8)
        layout.setSpacing(10)
        self.group = QButtonGroup(self)
        self.tiles: dict[str, Tile] = {}
        # a row where no tile has a line under its name (Yes / No) shows the names larger, centred
        bare = all(sub == "" for _key, _title, sub in choices)
        for key, title, sub in choices:
            tile = Tile(title, sub, bare)
            tile.clicked.connect(lambda _checked=False, chosen=key: (picked(chosen), clicked()))
            self.group.addButton(tile)
            layout.addWidget(tile, 1)
            self.tiles[key] = tile

    def Choice(self) -> str:
        return next((key for key, tile in self.tiles.items() if tile.isChecked()), "")

    def Pick(self, key: str) -> None:
        if key in self.tiles:
            self.tiles[key].setChecked(True)


class NumberedList(QWidget):
    def __init__(self, items: list[str]) -> None:
        super().__init__()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 6)
        self.grid.setHorizontalSpacing(8)
        self.grid.setColumnStretch(1, 1)
        self.labels: list[QLabel] = []
        self.SetItems(items)

    def SetItems(self, items: list[str]) -> None:
        while self.grid.count():
            self.grid.takeAt(0).widget().deleteLater()
        self.labels = []
        for row, text in enumerate(items):
            number = QLabel(f"{row + 1}.")
            number.setObjectName("dim")
            self.grid.addWidget(number, row, 0, Qt.AlignmentFlag.AlignTop)
            label = QLabel(text)
            label.setWordWrap(True)
            label.setOpenExternalLinks(True)
            self.grid.addWidget(label, row, 1)
            self.labels.append(label)


class Fields(QWidget):
    """Labelled line edits, with an optional faint suffix after the field (".duckdns.org")."""

    def __init__(self) -> None:
        super().__init__()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setColumnStretch(1, 1)

    def Add(self, label: str, placeholder: str = "", password: bool = False) -> tuple[QLabel, QLineEdit, QLabel]:
        row = self.grid.rowCount()
        caption = QLabel(label)
        caption.setObjectName("dim")
        self.grid.addWidget(caption, row, 0)
        field = QLineEdit()
        field.setPlaceholderText(placeholder)
        if password:
            field.setEchoMode(QLineEdit.EchoMode.Password)
        self.grid.addWidget(field, row, 1)
        suffix = QLabel("")
        suffix.setObjectName("faint")
        self.grid.addWidget(suffix, row, 2)
        return caption, field, suffix


class Poller:
    """Calls `work` on a worker thread every second and `done(result, error)` back on the main thread; a tick while
    the last call is still out is skipped."""

    def __init__(self, page: Page, work: Callable[[], object], done: Callable[[object, Exception | None], None]):
        self.page = page
        self.work = work
        self.done = done
        self.inFlight = False
        self.timer = QTimer(page)
        self.timer.timeout.connect(self._Tick)

    def Start(self) -> None:
        self.timer.start(POLL_MS)
        self._Tick()

    def Stop(self) -> None:
        self.timer.stop()

    def _Tick(self) -> None:
        if self.inFlight:
            return
        self.inFlight = True
        self.page.wizard.Run(self.work, self._Done, busy=False)

    def _Done(self, result, error: Exception | None) -> None:
        self.inFlight = False
        if self.timer.isActive():
            self.done(result, error)

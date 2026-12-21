"""Add Automaton's own dialogs (Qt offscreen): the game tiles with their bundled icons and Add manually, Esc
picking nothing, the found exe (one path or a list) in a monospaced unwrapped font with Add/Cancel, and the not
found box with Browse/Cancel."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from automaton_manager.desktop import ExeSearch

EXE = "Genshin-Automaton.exe"


@pytest.fixture
def window():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    app = widgets.QApplication.instance() or widgets.QApplication([])
    shown = widgets.QWidget()
    shown.resize(800, 600)
    yield shown
    shown.deleteLater()
    app.processEvents()


def test_EveryGameHasItsBundledIconAndItLoads(window) -> None:
    from PySide6.QtGui import QIcon

    from automaton_manager.desktop.window.automatons import GamePicker

    for game in ExeSearch.GAME_EXES:
        path = GamePicker.GameIconPath(game)
        assert path.is_file()
        assert not QIcon(str(path)).pixmap(64, 64).isNull()


def test_TheTilesAreTheThreeGamesThenAddManually(window) -> None:
    from automaton_manager.desktop.window.automatons.GamePicker import MANUAL, GamePickerDialog

    dialog = GamePickerDialog(window, "#f3f5fb")
    assert dialog.windowTitle() == "Add Automaton"
    assert [tile.text() for tile in dialog.tiles] == [*ExeSearch.GAME_EXES, MANUAL]
    assert all((not tile.icon().isNull()) and (tile.objectName() == "tile") for tile in dialog.tiles)
    dialog.tiles[1].click()
    assert (dialog.result(), dialog.choice) == (dialog.DialogCode.Accepted, "Honkai: Star Rail")


def test_EscPicksNothing(window) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from automaton_manager.desktop.window.automatons.GamePicker import GamePickerDialog

    dialog = GamePickerDialog(window, "#f3f5fb")
    dialog.show()
    QTest.keyClick(dialog, Qt.Key.Key_Escape)
    assert (dialog.result(), dialog.choice) == (dialog.DialogCode.Rejected, "")


def _Texts(dialog) -> list[str]:
    from PySide6.QtWidgets import QLabel

    return [label.text() for label in dialog.findChildren(QLabel)]


def test_OneExeFoundShowsItsWholePathUnwrapped(window) -> None:
    from automaton_manager.desktop.window.automatons.FoundExe import FoundExeDialog

    path = Path("C:/") / ("very long folder name " * 12) / EXE
    dialog = FoundExeDialog(window, EXE, [path])
    dialog.show()
    assert _Texts(dialog)[:2] == ["Found Genshin-Automaton at", str(path)]
    assert not dialog.pathLabel.wordWrap()
    # wider than the screen: the dialog stays on it and the path scrolls sideways
    assert dialog.width() <= window.screen().availableGeometry().width()
    assert dialog.pathScroll.horizontalScrollBar().maximum() > 0
    assert dialog.pathLabel.font().styleHint() == dialog.pathLabel.font().StyleHint.Monospace
    assert [dialog.addButton.text(), dialog.cancelButton.text()] == ["Add", "Cancel"]
    assert dialog.Chosen() == str(path)


def test_ShortPathsMakeTheDialogFitThem(window) -> None:
    from automaton_manager.desktop.window.automatons.FoundExe import FoundExeDialog

    path = Path("C:/Games/Automatons/Genshin") / EXE
    dialog = FoundExeDialog(window, EXE, [path])
    dialog.show()
    assert dialog.pathLabel.visibleRegion().boundingRect().width() >= dialog.pathLabel.sizeHint().width()


def test_SeveralFoundAreListedToPickOne(window) -> None:
    from automaton_manager.desktop.window.automatons.FoundExe import FoundExeDialog

    paths = [Path("C:/Games") / EXE, Path("D:/Copies/Genshin") / EXE]
    dialog = FoundExeDialog(window, EXE, paths)
    assert _Texts(dialog)[0] == "Found Genshin-Automaton in several places"
    assert [dialog.list.item(row).text() for row in range(dialog.list.count())] == [str(path) for path in paths]
    assert not dialog.list.wordWrap()
    assert dialog.Chosen() == str(paths[0])
    dialog.list.setCurrentRow(1)
    assert dialog.Chosen() == str(paths[1])


def test_NothingFoundOffersBrowse(window) -> None:
    from automaton_manager.desktop.window.automatons.FoundExe import BrowseBox

    box, browseButton = BrowseBox(window, EXE)
    assert (box.windowTitle(), box.text()) == ("Add Automaton", f"{EXE} not found. Browse for it?")
    assert [button.text() for button in box.buttons()] == ["Browse", "Cancel"]
    assert box.escapeButton().text() == "Cancel"
    assert browseButton.text() == "Browse"

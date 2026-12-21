"""Add Automaton: a game tile (window.GamePicker), then its exe is looked for (desktop.ExeSearch) on a worker thread
behind a "Searching..." dialog with Cancel, and what turns up is offered (window.FoundExe); the file picker opens
when nothing does, or right away for "Add manually". The path chosen goes through the same checks as before
(Rows._AddFromPath)."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import QDialog, QFileDialog, QLabel, QPushButton, QVBoxLayout

from automaton_manager.desktop import ExeSearch
from automaton_manager.desktop.framework.Theme import TokensFor
from automaton_manager.desktop.hoyolab.AccountPicker import CenterOver
from automaton_manager.desktop.hoyolab.MainThreadCall import Quietly
from automaton_manager.desktop.window.automatons.FoundExe import AskBrowse, ChooseFound
from automaton_manager.desktop.window.automatons.GamePicker import MANUAL, PickGame

FILE_DIALOG_ARGS = ("Select the automaton executable", "", "Executables (*.exe);;All files (*.*)")
SEARCH_DIALOG_SIZE = (320, 100)

log = logging.getLogger("automaton_manager.desktop")


def RunningExePaths(exeName: str) -> list[str]:
    # imported here: pywin32, and the tests swap this out
    from automaton_manager.agent.windows import Processes

    return Processes.ExePathsByName(exeName)


def SearchDrives() -> list[Path]:
    return ExeSearch.FixedDrives()


def IndexSearch(root: Path, exeName: str, cancelled: Callable[[], bool]) -> list[Path]:
    # imported here: Windows only, and the tests swap this out
    from automaton_manager.desktop.windows import NtfsIndex

    return NtfsIndex.Find(root, exeName, cancelled)


def _Search(exeName: str, known: list[str], cancel: threading.Event) -> list[Path]:
    return ExeSearch.Search(exeName, RunningExePaths(exeName), SearchDrives(), known, cancel.is_set, IndexSearch)


class AddAutomatonMixin:
    def _AddAutomaton(self) -> None:
        game = PickGame(self, TokensFor(self.theme)["fg"])
        if game == MANUAL:
            self._Browse()
            return
        if game not in ExeSearch.GAME_EXES:
            return
        exeName = ExeSearch.GAME_EXES[game]
        known = [str(row.entry.get("exe", "")) for row in self.rows]
        self.addButton.setEnabled(False)
        self._StartExeSearch(exeName, known)

    def _Browse(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, *FILE_DIALOG_ARGS)
        if path:
            self._AddFromPath(path)

    def _StartExeSearch(self, exeName: str, known: list[str]) -> None:
        cancel = threading.Event()
        dialog = QDialog(self)
        dialog.setWindowTitle("Searching...")
        dialog.setModal(True)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(f"Looking for {exeName}"))
        cancelButton = QPushButton("Cancel")
        cancelButton.clicked.connect(dialog.close)
        layout.addWidget(cancelButton)
        # the X and Esc close it too, and every way out stops the search
        dialog.finished.connect(lambda _result: cancel.set())
        dialog.finished.connect(dialog.deleteLater)
        CenterOver(self, dialog, SEARCH_DIALOG_SIZE)

        def Work() -> None:
            try:
                found = _Search(exeName, known, cancel)
            except Exception as error:
                log.warning("Searching for %s failed: %s", exeName, error)
                found = []
            self.mainThread.Soon(lambda: self._ExeSearchDone(dialog, exeName, found, cancel.is_set()))

        threading.Thread(target=Work, name="exe-search", daemon=True).start()

    def _ExeSearchDone(self, dialog: QDialog, exeName: str, found: list[Path], cancelled: bool) -> None:
        if not self.alive:
            return
        self.addButton.setEnabled(True)
        if cancelled:
            return
        Quietly(dialog.close)
        if not found:
            if AskBrowse(self, exeName):
                self._Browse()
            return
        path = ChooseFound(self, exeName, found)
        if path:
            self._AddFromPath(path)

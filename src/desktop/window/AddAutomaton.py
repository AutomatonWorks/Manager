"""+ Add automaton: which game it is for, then its exe is looked for (desktop.ExeSearch) on a worker thread behind a
"Searching..." dialog with Cancel, and only when nothing turns up does the file picker open. The path chosen goes
through the same checks as before (Rows._AddFromPath)."""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import QDialog, QFileDialog, QInputDialog, QLabel, QMessageBox, QPushButton, QVBoxLayout

from automaton_manager.desktop import ExeSearch
from automaton_manager.desktop.hoyolab.AccountPicker import CenterOver
from automaton_manager.desktop.hoyolab.MainThreadCall import Quietly

FILE_DIALOG_ARGS = ("Select the automaton executable", "", "Executables (*.exe);;All files (*.*)")
SEARCH_DIALOG_SIZE = (460, 130)
# a long path would stretch the dialog past the screen
SHOWN_FOLDER_CHARS = 70

log = logging.getLogger("automaton_manager.desktop")


def RunningExePaths(exeName: str) -> list[str]:
    # imported here: pywin32, and the tests swap this out
    from automaton_manager.agent.windows import Processes

    return Processes.ExePathsByName(exeName)


def SearchPlaces() -> list[tuple[Path, int]]:
    return ExeSearch.QuickFolders(os.environ, Path.home())


def SearchDrives() -> list[Path]:
    return ExeSearch.FixedDrives()


def _Search(exeName: str, known: list[str], cancel: threading.Event, status: Callable[[str], None]) -> list[Path]:
    found = ExeSearch.QuickSearch(exeName, RunningExePaths(exeName), SearchPlaces(), known)
    if found or cancel.is_set():
        return found
    return ExeSearch.DeepSearch(exeName, SearchDrives(), known, lambda folder: status(str(folder)), cancel.is_set)


def _Shortened(text: str) -> str:
    return text if (len(text) <= SHOWN_FOLDER_CHARS) else ("..." + text[-(SHOWN_FOLDER_CHARS - 3):])


class AddAutomatonMixin:
    def _AddAutomaton(self) -> None:
        games = list(ExeSearch.GAME_EXES)
        game, ok = QInputDialog.getItem(self, "Add automaton", "Which game is it for?", games, 0, False)
        if (not ok) or (game not in ExeSearch.GAME_EXES):
            return
        exeName = ExeSearch.GAME_EXES[game]
        known = [str(row.entry.get("exe", "")) for row in self.rows]
        self.addButton.setEnabled(False)
        self._StartExeSearch(exeName, known)

    def _StartExeSearch(self, exeName: str, known: list[str]) -> None:
        cancel = threading.Event()
        dialog = QDialog(self)
        dialog.setWindowTitle("Searching...")
        dialog.setModal(True)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(f"Looking for {exeName}"))
        folder = QLabel("in the usual places")
        folder.setObjectName("dim")
        layout.addWidget(folder)
        cancelButton = QPushButton("Cancel")
        cancelButton.clicked.connect(dialog.close)
        layout.addWidget(cancelButton)
        # the X and Esc close it too, and every way out stops the walk
        dialog.finished.connect(lambda _result: cancel.set())
        dialog.finished.connect(dialog.deleteLater)
        CenterOver(self, dialog, SEARCH_DIALOG_SIZE)

        def Status(text: str) -> None:
            self.mainThread.Soon(lambda: Quietly(lambda: folder.setText(_Shortened(text))))

        def Work() -> None:
            try:
                found = _Search(exeName, known, cancel, Status)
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
        path = self._ChooseExe(exeName, found)
        if path:
            self._AddFromPath(path)

    def _ChooseExe(self, exeName: str, found: list[Path]) -> str:
        """The exe to add, or "" for none."""
        if len(found) == 1:
            answer = QMessageBox.question(self, "Add automaton", f"Add {found[0]}?")
            return str(found[0]) if (answer == QMessageBox.StandardButton.Yes) else ""
        if found:
            paths = [str(path) for path in found]
            path, ok = QInputDialog.getItem(self, "Add automaton", f"{exeName} was found in more than one place:",
                                            paths, 0, False)
            return path if ok else ""
        answer = QMessageBox.question(self, "Add automaton", f"{exeName} was not found. Browse for it?")
        if answer != QMessageBox.StandardButton.Yes:
            return ""
        path, _filter = QFileDialog.getOpenFileName(self, *FILE_DIALOG_ARGS)
        return path

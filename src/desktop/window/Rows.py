"""Adding, removing and reordering automaton rows (Ultra's gui/mixins/rows.py). The rows are agent.json's
`automatons`: every change is saved there at once and the running agent picks the new list up."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog, QMessageBox

from automaton_manager.agent import AutomatonManifest
from automaton_manager.agent.AutomatonManifest import Manifest, ManifestError
from automaton_manager.agent.HoyolabAccounts import HoyolabAccounts
from automaton_manager.desktop.framework.Theme import TokensFor
from automaton_manager.desktop.window.AccountReuse import OfferExistingAccounts
from automaton_manager.desktop.window.AutomatonRow import AutomatonRow, EntryDataDir

FILE_DIALOG_ARGS = ("Select the automaton executable", "", "Executables (*.exe);;All files (*.*)")
SAVED_FLASH_MS = 1200

log = logging.getLogger("automaton_manager.desktop")


def ReadManifest(entry: dict) -> Manifest | None:
    """The manifest the automaton exported into its data folder, if it did yet (the agent exports a missing or stale
    one when it loads the automatons)."""
    try:
        return AutomatonManifest.Load(AutomatonManifest.FindIn(EntryDataDir(entry)))
    except ManifestError:
        return None


def ExeProblem(exePath: str) -> str:
    """Why this file cannot be an automaton, or "" (what LocalAutomatons and the run orders accept)."""
    exe = Path(exePath)
    if (not exe.is_absolute()) or (exe.suffix.lower() != ".exe") or (not exe.is_file()):
        return f"{exe.name}:\n\nnot an existing .exe file"
    return ""


class RowsMixin:
    def _AddAutomaton(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, *FILE_DIALOG_ARGS)
        if not path:
            return
        reason = ExeProblem(path)
        if reason:
            QMessageBox.critical(self, "Can't add this automaton", reason)
            return
        self._FinishAdd({"exe": str(Path(path)), "dataDir": ""})

    def _FinishAdd(self, entry: dict) -> None:
        row = self._AddRow(entry)
        self._SaveRows()
        log.info("Added %s (%s)", row.name, entry["exe"])
        OfferExistingAccounts(self, HoyolabAccounts(self.backend.dataDir), row.name)

    def _AddRow(self, entry: dict) -> AutomatonRow:
        iconColor = TokensFor(self.theme)["dim"]
        row = AutomatonRow(self.listFrame, entry, ReadManifest(entry), onDelete=self._DeleteRow,
                           onMove=self._MoveRow, onStart=self._StartRowAutomaton, iconColor=iconColor)
        self.rows.append(row)
        self._RegridRows()
        return row

    def _DeleteRow(self, row: AutomatonRow) -> None:
        self.rows.remove(row)
        self._listLayout.removeWidget(row)
        row.deleteLater()
        self._RegridRows()
        self._SaveRows()

    def _MoveRow(self, row: AutomatonRow, delta: int) -> None:
        i = self.rows.index(row)
        j = i + delta
        if 0 <= j < len(self.rows):
            self.rows[i], self.rows[j] = self.rows[j], self.rows[i]
            self._RegridRows()
            self._SaveRows()

    def _RegridRows(self) -> None:
        # the layout's item order IS the visual/run order, so every rebuild just re-inserts each row before the
        # trailing stretch (added once in Layout's _BuildListPanel)
        for row in self.rows:
            self._listLayout.removeWidget(row)
        for i, row in enumerate(self.rows):
            self._listLayout.insertWidget(i, row)

    def _SaveRows(self) -> None:
        """Writes the rows to agent.json (read fresh, so the rest of it stays as the agent or the pairing left it) and
        hands the new list to the running agent."""
        try:
            self._WriteRunOptions(self._GatherRunOptions())
        except Exception as error:
            QMessageBox.critical(self, "Save", f"Could not save:\n{error}")
            return
        self.backend.ReloadAutomatons()
        self.autosaveLabel.setText("Saved")
        QTimer.singleShot(SAVED_FLASH_MS, lambda: self.autosaveLabel.setText("Auto-save on"))

    def _RefreshRowStatus(self) -> None:
        """The agent's view of each automaton, in agent.json order like its rows."""
        snapshot = self.backend.Automatons()
        for index, row in enumerate(self.rows):
            entry = snapshot[index] if (len(snapshot) == len(self.rows)) else None
            row.SetStatus(StatusText(entry))
            row.SetAutomatonMissing(bool(entry and entry.get("missing")))

    def _StartRowAutomaton(self, row: AutomatonRow) -> None:
        error = self.backend.StartAutomaton(row.name)
        if error:
            QMessageBox.warning(self, "Start automaton", error)
            return
        row.SetAutomatonMissing(False)


def StatusText(entry: dict | None) -> str:
    if entry is None:
        return "status unknown"
    status = entry.get("status", {})
    return status.get("problem") or status.get("state") or "status unknown"

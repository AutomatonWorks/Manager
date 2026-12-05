"""Adding and removing automaton rows (Ultra's gui/mixins/rows.py). The rows are agent.json's `automatons`: every
change is saved there at once and the running agent picks the new list up."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMessageBox

from automaton_manager.agent import AutomatonManifest
from automaton_manager.agent.AgentConfig import AgentConfig
from automaton_manager.agent.AutomatonManifest import Manifest, ManifestError
from automaton_manager.agent.HoyolabAccounts import HoyolabAccounts
from automaton_manager.desktop.framework.Theme import TokensFor
from automaton_manager.desktop.window.AccountReuse import OfferExistingAccounts
from automaton_manager.desktop.window.AutomatonRow import AutomatonRow, EntryDataDir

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
    def _AddFromPath(self, path: str) -> None:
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
                           onStart=self._StartRowAutomaton, iconColor=iconColor)
        self.rows.append(row)
        # before the trailing stretch added once in Layout's _BuildListPanel
        self._listLayout.insertWidget(len(self.rows) - 1, row)
        return row

    def _DeleteRow(self, row: AutomatonRow) -> None:
        self.rows.remove(row)
        self._listLayout.removeWidget(row)
        row.deleteLater()
        self._SaveRows()

    def _SaveRows(self) -> None:
        """Writes the rows to agent.json (read fresh, so the rest of it stays as the agent or the pairing left it) and
        hands the new list to the running agent."""
        try:
            config = AgentConfig.Load(self.backend.dataDir)
            config.automatons = [dict(row.entry) for row in self.rows]
            config.Save(self.backend.dataDir)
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

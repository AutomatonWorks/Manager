"""RUN ALL and STOP (Ultra's gui/mixins/run.py and the __DONE__ handling of log.py) and the form's auto-save (Ultra's
config_io.py _autosave_tick). The run itself is the agent's run engine, the same one the dashboard drives, so the
buttons follow it whoever started the run."""

from __future__ import annotations

import logging

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMessageBox

from automaton_manager.agent.AgentConfig import AgentConfig
from automaton_manager.agent.RunSteps import RunStep
from automaton_manager.desktop.window.Rows import SAVED_FLASH_MS
from automaton_manager.desktop.window.RunOptions import WHEN_DONE_VALUES, SafeInt

# poll the form; write agent.json on any real change
AUTOSAVE_MS = 1500
DEFAULT_LAUNCH_TIMEOUT = 1800
DEFAULT_STALL_TIMEOUT = 600

log = logging.getLogger("automaton_manager.desktop")


class RunControlMixin:
    def _GatherRunOptions(self) -> dict:
        return {"automatons": [row.ToEntry() for row in self.rows],
                "launchTimeout": SafeInt(self.gTimeout.text(), DEFAULT_LAUNCH_TIMEOUT),
                "stallTimeout": SafeInt(self.gStall.text(), DEFAULT_STALL_TIMEOUT),
                "whenDone": WHEN_DONE_VALUES.get(self.gWhenDone.Get(), "disable")}

    def _WriteRunOptions(self, options: dict) -> None:
        """agent.json read fresh, so its connection and pairing stay as they are."""
        config = AgentConfig.Load(self.backend.dataDir)
        config.automatons = options["automatons"]
        config.launchTimeout = options["launchTimeout"]
        config.stallTimeout = options["stallTimeout"]
        config.whenDone = options["whenDone"]
        config.Save(self.backend.dataDir)
        self._savedRunOptions = options

    def _AutosaveTick(self) -> None:
        options = self._GatherRunOptions()
        if options == self._savedRunOptions:
            return
        try:
            self._WriteRunOptions(options)
        except Exception as error:
            log.warning("Auto-save failed: %s", error)
            return
        self.autosaveLabel.setText("Saved")
        QTimer.singleShot(SAVED_FLASH_MS, lambda: self.autosaveLabel.setText("Auto-save on"))

    def _StartRun(self, unattended: bool = False) -> None:
        if self.backend.engine.IsRunning():
            return
        options = self._GatherRunOptions()
        steps = [RunStep(automaton=row.name, target=entry["launchMode"], onFinish=entry["onFinish"],
                         timeout=entry["timeout"])
                 for row, entry in zip(self.rows, options["automatons"], strict=True) if entry["enabled"]]
        try:
            self._WriteRunOptions(options)
        except Exception as error:
            log.warning("Auto-save failed: %s", error)
        problems = self.backend.engine.StartLocal(steps)
        if problems:
            # a scheduled run must never block on a modal nobody is there to dismiss
            if unattended:
                log.error("Scheduled run not started. %s", " ".join(problems))
            else:
                QMessageBox.critical(self, "Can't start the run", "Fix these first:\n\n- " + "\n- ".join(problems))
            return
        self._localRun = True
        self._runUnattended = unattended
        self.logBox.clear()
        self._WatchRun()

    def _StopRun(self) -> None:
        self.backend.engine.Stop()
        self.stopButton.setEnabled(False)

    def _WatchRun(self) -> None:
        engine = self.backend.engine
        running = engine.IsRunning()
        self.runButton.setEnabled(not running)
        self.stopButton.setEnabled(running and not engine.stopEvent.is_set())
        if running or not self._localRun:
            return
        self._localRun = False
        # the engine already logged the reason; a Stop ends the run without one
        if engine.haltReason and not self._runUnattended:
            QMessageBox.critical(self, "Run stopped", engine.haltReason)

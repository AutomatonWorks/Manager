"""The Schedule menu (Ultra's gui/mixins/schedule.py): the daily queue run, a Windows scheduled task
(desktop.DailyRun)."""

from __future__ import annotations

import logging

from PySide6.QtWidgets import QInputDialog, QMenu, QMessageBox

from automaton_manager.desktop import DailyRun

TIME_DIALOG_SIZE = (340, 150)

log = logging.getLogger("automaton_manager.desktop")


class ScheduleMixin:
    def _RebuildScheduleMenu(self, menu: QMenu) -> None:
        # The scheduled task is the source of truth (nothing mirrored in agent.json), so an edit made in the Windows
        # Task Scheduler shows up here. clear() deletes the previous toggle QAction: the var is bound to the new one
        # before it is set, or Set() reaches the deleted widget.
        menu.clear()
        at = DailyRun.ScheduledTime()
        toggle = menu.addAction("Run the queue daily")
        toggle.setCheckable(True)
        toggle.toggled.connect(lambda _checked: self._ToggleSchedule())
        self.scheduleVar.Bind(toggle)
        self.scheduleVar.Set(bool(at))
        change = menu.addAction("Change time...")
        change.setEnabled(bool(at))
        change.triggered.connect(self._SetScheduleTime)
        menu.addSeparator()
        status = menu.addAction(f"Next run: {DailyRun.NextRunLabel(at)}" if at else "Not scheduled")
        status.setEnabled(False)

    def _ToggleSchedule(self) -> None:
        if self.scheduleVar.Get():
            self._SetScheduleTime()
            return
        error = DailyRun.ClearSchedule()
        if error:
            self.scheduleVar.Set(True)
            QMessageBox.critical(self, "Schedule", error)
            return
        log.info("Daily queue run disabled.")

    def _SetScheduleTime(self) -> None:
        current = DailyRun.ScheduledTime()
        dialog = QInputDialog(self)
        dialog.setWindowTitle("Daily queue run")
        dialog.setLabelText("Run the whole queue every day at (24h HH:MM).\nThe PC wakes from sleep for it.")
        if current:
            dialog.setTextValue(current)
        self._CenterOverApp(dialog, size=TIME_DIALOG_SIZE)
        accepted = dialog.exec()
        value = (dialog.textValue() if accepted else "").strip()
        dialog.deleteLater()
        if not value:
            self.scheduleVar.Set(bool(current))
            return
        error = DailyRun.SetSchedule(value)
        if error:
            self.scheduleVar.Set(bool(current))
            QMessageBox.critical(self, "Schedule", error)
            return
        self.scheduleVar.Set(True)
        log.info("Daily queue run scheduled for %s (%s); the PC wakes for it.", value, DailyRun.NextRunLabel(value))

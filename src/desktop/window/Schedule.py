"""The Schedule menu (Ultra's gui/mixins/schedule.py): the daily queue run. The new system has no local queue to
schedule yet, so the menu keeps Ultra's items, disabled, with the reason."""

from __future__ import annotations

from PySide6.QtWidgets import QMenu

from automaton_manager.desktop.framework import Pending


class ScheduleMixin:
    def _RebuildScheduleMenu(self, menu: QMenu) -> None:
        # rebuilt on every open like Ultra's (whose Task Scheduler entry was the source of truth); clear() deletes the
        # previous toggle QAction, so the var is bound to the new one
        menu.clear()
        toggle = menu.addAction("Run the queue daily")
        toggle.setCheckable(True)
        self.scheduleVar.Bind(toggle)
        toggle.setEnabled(False)
        menu.addAction("Change time...").setEnabled(False)
        menu.addSeparator()
        menu.addAction("Not scheduled").setEnabled(False)
        menu.addAction(Pending.PendingText(Pending.SCHEDULES)).setEnabled(False)

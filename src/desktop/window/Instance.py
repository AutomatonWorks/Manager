"""The single-instance control channel (Ultra's gui/mixins/instance.py): a second launch signals this one instead of
opening a duplicate window, and the daily task's run-queue launch hands its run over to it."""

from __future__ import annotations

import logging

from automaton_manager.desktop import SingleInstance

log = logging.getLogger("automaton_manager.desktop")


class InstanceMixin:
    def _InstanceShow(self) -> str:
        self.mainThread.Soon(self._Restore)
        return SingleInstance.REPLY_OK

    def _InstanceRunQueue(self) -> str:
        """The scheduled run-queue launch asking this window to run the queue: it owns the screen, so it runs here
        (with its guards and log) instead."""
        if self.backend.engine.IsRunning():
            return SingleInstance.REPLY_BUSY

        def StartOnGuiThread() -> None:
            log.info("Scheduled queue run starting.")
            self._StartRun(unattended=True)

        self.mainThread.Soon(StartOnGuiThread)
        return SingleInstance.REPLY_OK

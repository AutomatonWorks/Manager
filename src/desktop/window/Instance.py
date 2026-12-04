"""The single-instance control channel (Ultra's gui/mixins/instance.py): a second launch signals this one instead of
opening a duplicate window. Ultra's RUNQUEUE verb (the scheduled headless queue run) waits for the run queue."""

from __future__ import annotations

from automaton_manager.desktop import SingleInstance


class InstanceMixin:
    def _InstanceShow(self) -> str:
        self.mainThread.Soon(self._Restore)
        return SingleInstance.REPLY_OK

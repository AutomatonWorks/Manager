"""The single-instance control channel (Ultra's gui/mixins/instance.py): a second launch signals this one instead of
opening a duplicate window."""

from __future__ import annotations

from automaton_manager.desktop import SingleInstance


class InstanceMixin:
    def _InstanceShow(self) -> str:
        self.mainThread.Soon(self._Restore)
        return SingleInstance.REPLY_OK

    def _InstanceQuit(self) -> str:
        self.mainThread.Soon(self._Quit)
        return SingleInstance.REPLY_OK

"""The in-app log box (Ultra's gui/mixins/log.py). Ultra's worker threads queued their lines for the Qt thread;
here every thread logs through Python's logging, the LogBuffer handler keeps the lines, and this drain (ticked by
the window's QTimer) appends the new ones."""

from __future__ import annotations

from PySide6.QtGui import QTextCursor


class LogMixin:
    def _DrainLog(self) -> None:
        lines, self._shownLogCount = self.logBuffer.Since(self._shownLogCount)
        if not lines:
            return
        for line in lines:
            self.logBox.appendPlainText(line)
        self.logBox.moveCursor(QTextCursor.MoveOperation.End)

"""Runs a callable on the Qt main thread from a worker thread (Ultra's _call_soon)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, Signal


class MainThreadCall(QObject):
    # emitted from any thread; the receiver lives on the main thread, so Qt queues the call there
    _requested = Signal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._requested.connect(self._Run)

    def Soon(self, function: Callable[[], None]) -> None:
        self._requested.emit(function)

    def _Run(self, function: Callable[[], None]) -> None:
        function()


def Quietly(function: Callable[[], None]) -> None:
    """Swallows the RuntimeError Qt raises when a deleted widget is touched: a status update racing the dialog it
    targets being closed is harmless."""
    try:
        function()
    except RuntimeError:
        pass

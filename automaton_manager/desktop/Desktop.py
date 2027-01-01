"""The `desktop` mode: brings an already running client back instead of opening a second one, elevates itself, then
runs the window and its tray until Quit."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from automaton_manager.desktop import Elevation, SingleInstance, UnpackedFolders
from automaton_manager.desktop.LogBuffer import LogBuffer
from automaton_manager.updates import ExeSwap

# Qt's raw default OS font (~8.25pt on Windows) reads as tiny/aliased on every label with no explicit override
BASE_FONT_POINT_SIZE = 10


def RunDesktop(dataDir: Path, minimized: bool, argv: list[str], afterUpdate: str = "") -> int:
    # the old version is still closing: its single-instance port would answer below and this one would exit
    if afterUpdate:
        ExeSwap.WaitForExit(afterUpdate)
    # Done BEFORE elevation so re-launching never pops a UAC prompt (a non-elevated launcher can still reach the
    # elevated instance over the loopback control socket). --minimized (autostart) only probes: it must not yank the
    # window out of the tray.
    if SingleInstance.SignalExisting(show=not minimized):
        return 0
    if not Elevation.IsAdmin():
        return 0 if Elevation.RelaunchElevated(argv) else 1
    # Qt is imported only here: the other modes (and the Linux server) never need it
    from PySide6.QtWidgets import QApplication

    from automaton_manager.agent.windows import Firewall
    from automaton_manager.desktop.Backend import Backend
    from automaton_manager.desktop.MainWindow import MainWindow

    logBuffer = LogBuffer()
    logging.getLogger().addHandler(logBuffer)
    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    font = app.font()
    font.setPointSize(BASE_FONT_POINT_SIZE)
    app.setFont(font)
    # video calls and the local server take inbound traffic in this process
    Firewall.EnsureInBackground()
    UnpackedFolders.RemoveInBackground()
    window = MainWindow(Backend(dataDir), logBuffer)
    window.Start(minimized)
    return app.exec()

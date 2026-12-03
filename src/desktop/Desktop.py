"""The `desktop` mode: elevates itself first, then runs the tray client until Quit."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from automaton_manager.desktop import Elevation
from automaton_manager.desktop.LogBuffer import LogBuffer


def RunDesktop(dataDir: Path, minimized: bool, argv: list[str]) -> int:
    if not Elevation.IsAdmin():
        return 0 if Elevation.RelaunchElevated(argv) else 1
    # Qt is imported only here: the other modes (and the Linux server) never need it
    from PySide6.QtWidgets import QApplication

    from automaton_manager.desktop.TrayApp import TrayApp

    logBuffer = LogBuffer()
    logging.getLogger().addHandler(logBuffer)
    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    tray = TrayApp(app, dataDir, logBuffer)
    tray.Start(minimized)
    return app.exec()

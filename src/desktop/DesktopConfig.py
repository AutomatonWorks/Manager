"""The desktop window's own settings, in desktop.json inside the data folder: what Ultra kept in its yml for the window
only (geometry, theme, start the local server at launch), the log box's level and the debug log file. agent.json stays the agent's."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from automaton_manager.shared.JsonConfig import ReadConfig, WriteConfig

FILE_NAME = "desktop.json"


@dataclass
class DesktopConfig:
    # Tk's "WxH+X+Y", as Ultra stored it
    windowGeometry: str = ""
    uiTheme: str = "dark"
    # standalone PCs start their manager with the app unless the user unticks it
    serverAutostart: bool = True
    # the lowest level the log box shows; the local server is chatty at INFO
    logLevel: str = "WARNING"
    # DebugLogFile: everything, DEBUG included, to logs/ in the data folder
    debugLogFile: bool = False

    @classmethod
    def Load(cls, dataDir: Path) -> DesktopConfig:
        return ReadConfig(cls, dataDir / FILE_NAME)

    def Save(self, dataDir: Path) -> None:
        WriteConfig(self, dataDir / FILE_NAME)

"""Reading and writing the window's settings (Ultra's gui/mixins/config_io.py): the initial load of desktop.json and
the rows from agent.json, and the window geometry/theme persistence. Ultra kept all of it in one yml; here the
window's own state lives in desktop.json and the connection and automatons in agent.json."""

from __future__ import annotations

import logging
import os
import re

from PySide6.QtWidgets import QMessageBox

from automaton_manager.agent.AgentConfig import FILE_NAME as AGENT_FILE_NAME
from automaton_manager.agent.AgentConfig import SERVER, AgentConfig
from automaton_manager.desktop.DesktopConfig import DesktopConfig
from automaton_manager.server.ServerConfig import FILE_NAME as SERVER_FILE_NAME
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.shared.JsonConfig import ConfigUnreadable, ReadConfig

GEOMETRY_SAVE_DELAY_MS = 800
GEOMETRY_PATTERN = re.compile(r"^(\d+)x(\d+)([+-]\d+)([+-]\d+)$")

log = logging.getLogger("automaton_manager.desktop")


class UiStateMixin:
    # True when desktop.json exists but could not be parsed: the window then holds defaults, which must never be
    # written over the user's file
    _desktopUnreadable = False

    def _LoadInitial(self) -> DesktopConfig:
        try:
            return DesktopConfig.Load(self.backend.dataDir)
        except ConfigUnreadable as error:
            self._desktopUnreadable = True
            QMessageBox.warning(self, "Config", f"Could not load the window settings:\n{error}\n\n"
                                "Saving them is off until the file is fixed and the app restarted.")
            return DesktopConfig()

    def _Populate(self, initial: DesktopConfig) -> None:
        agentConfig = AgentConfig.Load(self.backend.dataDir)
        remote = agentConfig.mode == SERVER
        self.remoteConnectVar.Set(remote)
        # the two are mutually exclusive: a paired PC never also hosts its own server at launch
        self.serverAutostartVar.Set(initial.serverAutostart and not remote)
        self._SetLogLevel(initial.logLevel, save=False)
        self._SetDebugLog(initial.debugLogFile, save=False)
        # read without ServerConfig.Load, which would create server.json on a PC that only connects to a server
        try:
            self.webPort.setText(str(ReadConfig(ServerConfig, self.backend.dataDir / SERVER_FILE_NAME).port))
        except ConfigUnreadable as error:
            log.warning("could not read the server settings: %s", error)
        for entry in agentConfig.automatons:
            self._AddRow(entry)
        self._SyncServerPanel()

    def _RestoreGeometry(self, spec: str) -> None:
        """Parses Tk's "WxHsXsY" geometry string (s = +/-), the format Ultra stored, so its parser carries over."""
        match = GEOMETRY_PATTERN.match(spec)
        if not match:
            return
        width, height, x, y = (int(value) for value in match.groups())
        self.resize(width, height)
        self.move(x, y)

    def _GeometryString(self) -> str:
        """The inverse of _RestoreGeometry. A negative x/y (a monitor left of/above the primary) must not get a '+'
        prefix on top of its own '-', or GEOMETRY_PATTERN can't parse it back."""
        return f"{self.width()}x{self.height()}{self.x():+d}{self.y():+d}"

    def _OnConfigure(self, _event=None) -> None:
        if not hasattr(self, "_geomSaveTimer"):
            # a resize/move Qt fires during window construction, before __init__ gets here
            return
        self._geomSaveTimer.start(GEOMETRY_SAVE_DELAY_MS)

    def _SaveUiState(self) -> None:
        """Persists window geometry, theme, the local server's start-at-launch tick, the log level and the debug log
        file tick."""
        if self._desktopUnreadable:
            return
        try:
            config = DesktopConfig(windowGeometry=self._GeometryString(), uiTheme=self.theme,
                                   serverAutostart=self.serverAutostartVar.Get(),
                                   logLevel=self.logBuffer.ShownLevelName(), debugLogFile=self.debugLogVar.Get())
            config.Save(self.backend.dataDir)
        except OSError as error:
            log.warning("could not save the window settings: %s", error)

    def _SaveMode(self, mode: str) -> None:
        """agent.json's mode, read fresh so the automatons and the pairing stay as they are."""
        config = AgentConfig.Load(self.backend.dataDir)
        config.mode = mode
        config.Save(self.backend.dataDir)

    def _OpenConfigFile(self) -> None:
        path = self.backend.dataDir / AGENT_FILE_NAME
        if not path.is_file():
            AgentConfig.Load(self.backend.dataDir).Save(self.backend.dataDir)
        try:
            os.startfile(path)
        except OSError as error:
            QMessageBox.critical(self, "Config", f"Could not open {path}:\n{error}")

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
from automaton_manager.desktop.window.RunOptions import WHEN_DONE_LABELS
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
        # read without ServerConfig.Load, which would create server.json on a PC that only connects to a server
        try:
            self.webPort.setText(str(ReadConfig(ServerConfig, self.backend.dataDir / SERVER_FILE_NAME).port))
        except ConfigUnreadable as error:
            log.warning("could not read the server settings: %s", error)
        self.gTimeout.setText(str(agentConfig.launchTimeout))
        self.gStall.setText(str(agentConfig.stallTimeout))
        whenDoneLabel = WHEN_DONE_LABELS.get(agentConfig.whenDone, WHEN_DONE_LABELS["disable"])
        if whenDoneLabel not in [self.gWhenDone.itemText(index) for index in range(self.gWhenDone.count())]:
            whenDoneLabel = WHEN_DONE_LABELS["disable"]
        self.gWhenDone.Set(whenDoneLabel)
        for entry in agentConfig.automatons:
            self._AddRow(entry)
        self._savedRunOptions = self._GatherRunOptions()
        self.pathLabel.setText(str(self.backend.dataDir / AGENT_FILE_NAME))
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
        """Persists window geometry, theme and the local server's start-at-launch tick."""
        if self._desktopUnreadable:
            return
        try:
            config = DesktopConfig(windowGeometry=self._GeometryString(), uiTheme=self.theme,
                                   serverAutostart=self.serverAutostartVar.Get())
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

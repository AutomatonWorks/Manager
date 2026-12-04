"""The client agent's settings, in agent.json inside the data folder.

clientId is generated once and never changes. managerUrl and agentToken point at a remote manager (mode
"server"); standalone mode ignores them and connects to its own server, without writing that local address here.
"""

from __future__ import annotations

import socket
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from automaton_manager.agent.RunSteps import RunSettings
from automaton_manager.shared.JsonConfig import ReadConfig, WriteConfig

FILE_NAME = "agent.json"
# standalone: this PC hosts the manager and is its only client; server: this PC is a client of managerUrl
STANDALONE = "standalone"
SERVER = "server"


@dataclass
class AgentConfig:
    mode: str = STANDALONE
    clientId: str = ""
    # shown on the dashboard; the PC's name until the user sets one
    name: str = ""
    managerUrl: str = ""
    agentToken: str = ""
    # the automatons of this PC: [{"exe": absolute path, "dataDir": its data folder, "" = the exe's folder}], plus the
    # desktop window's run options per row: enabled, launchMode, onFinish, timeout (seconds, 0 = launchTimeout)
    automatons: list[dict] = field(default_factory=list)
    # the run engine's limits (the window's Timeouts...) and its power action after a clean queue
    launchTimeout: int = 1800
    stallTimeout: int = 600
    whenDone: str = "disable"
    pollInterval: float = 1.0

    def ToRunSettings(self) -> RunSettings:
        return RunSettings(launchTimeout=self.launchTimeout, stallTimeout=self.stallTimeout, whenDone=self.whenDone,
                           pollInterval=self.pollInterval)

    @classmethod
    def Load(cls, dataDir: Path) -> AgentConfig:
        config = ReadConfig(cls, dataDir / FILE_NAME)
        if config.clientId == "":
            config.clientId = uuid.uuid4().hex
            config.Save(dataDir)
        if config.name == "":
            config.name = socket.gethostname()
        return config

    def Save(self, dataDir: Path) -> None:
        WriteConfig(self, dataDir / FILE_NAME)

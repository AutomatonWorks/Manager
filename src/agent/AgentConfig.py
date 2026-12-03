"""The client agent's settings, in agent.json inside the data folder.

clientId is generated once and never changes. managerUrl and agentToken point at a remote manager; standalone mode
ignores them and connects to its own server, without writing that local address here.
"""

from __future__ import annotations

import socket
import uuid
from dataclasses import dataclass
from pathlib import Path

from automaton_manager.shared.JsonConfig import ReadConfig, WriteConfig

FILE_NAME = "agent.json"


@dataclass
class AgentConfig:
    clientId: str = ""
    # shown on the dashboard; the PC's name until the user sets one
    name: str = ""
    managerUrl: str = ""
    agentToken: str = ""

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

"""The server's own settings, in server.json inside the data folder. A missing file starts from the defaults and gets
a fresh agent token."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from pathlib import Path

from automaton_manager.shared.JsonConfig import ReadConfig, WriteConfig

FILE_NAME = "server.json"
DEFAULT_PORT = 8420


@dataclass
class ServerConfig:
    host: str = "127.0.0.1"
    port: int = DEFAULT_PORT
    # what client agents present to connect; generated on the first start
    agentToken: str = ""

    @classmethod
    def Load(cls, dataDir: Path) -> ServerConfig:
        config = ReadConfig(cls, dataDir / FILE_NAME)
        if config.agentToken == "":
            config.agentToken = secrets.token_urlsafe(32)
            config.Save(dataDir)
        return config

    def Save(self, dataDir: Path) -> None:
        WriteConfig(self, dataDir / FILE_NAME)

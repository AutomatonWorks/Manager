"""Phone access settings in <data>/phone_access.json. The DDNS token is not here: it lives in the SecretStore."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from automaton_manager.shared.JsonConfig import ReadConfig, WriteConfig

FILE_NAME = "phone_access.json"
OFF = "off"
ADDRESS = "address"
DDNS = "ddns"
TOKEN_SECRET = "phoneAccessToken"


@dataclass
class PhoneAccessConfig:
    mode: str = OFF
    # address mode: what the user typed; ddns: https://<name>/ with the port when it is not 443
    url: str = ""
    provider: str = ""
    name: str = ""
    # the address asked for; "" = this machine's LAN IP, re-checked and updated when it changes
    ip: str = ""
    # what the name's record points at now
    pointsAt: str = ""
    # the HTTPS listener's last port
    port: int = 0
    # "YYYY-MM-DD", "" without a certificate
    certExpires: str = ""
    renewError: str = ""
    # epoch of the last failed renewal, so a failure is retried a day later rather than every check
    renewFailedAt: float = 0.0
    # epoch of the last address sent to the provider; 0 = never (configs from before it was kept)
    addressUpdated: float = 0.0
    # epoch of the last failed keep-alive, retried a day later like a renewal
    addressFailedAt: float = 0.0

    @classmethod
    def Load(cls, dataDir: Path) -> PhoneAccessConfig:
        return ReadConfig(cls, dataDir / FILE_NAME)

    def Save(self, dataDir: Path) -> None:
        WriteConfig(self, dataDir / FILE_NAME)

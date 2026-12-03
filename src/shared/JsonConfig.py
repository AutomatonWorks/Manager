"""Settings files as JSON objects that map onto a dataclass.

A file that exists but cannot be read is never overwritten: reading raises ConfigUnreadable and the user fixes or
deletes it. Unknown keys are ignored, missing ones take the dataclass default.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

from automaton_manager.shared.AtomicFile import WriteTextAtomic


class ConfigUnreadable(Exception):
    pass


def ReadConfig[ConfigType](configClass: type[ConfigType], path: Path) -> ConfigType:
    if not path.exists():
        return configClass()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ConfigUnreadable(f"{path}: {error}") from error
    if not isinstance(raw, dict):
        raise ConfigUnreadable(f"{path}: not a JSON object")
    known = {field.name for field in dataclasses.fields(configClass)}
    return configClass(**{key: value for key, value in raw.items() if key in known})


def WriteConfig(config: object, path: Path) -> None:
    WriteTextAtomic(path, json.dumps(dataclasses.asdict(config), indent=2) + "\n")

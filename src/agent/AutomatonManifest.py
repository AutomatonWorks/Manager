"""An automaton's manifest (<App>.manifest.json, written by the automaton next to its conf): what it is called,
its versions, its launch modes and macros, the account settings the manager may change, and where its remote API
listens. The manager only knows an automaton through this file; it never reads the automaton's other files.

Accepted versions: SUPPORTED_VERSIONS. Anything else is refused saying what to update (the automaton, or Automaton
Manager when the manifest is newer) instead of showing an empty automaton.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED_VERSIONS = (5,)
FILE_SUFFIX = ".manifest.json"


class ManifestError(Exception):
    pass


@dataclass(frozen=True)
class LaunchMode:
    key: str
    label: str
    needsStage: bool
    endsInGame: bool


@dataclass(frozen=True)
class Macro:
    macroId: str
    label: str
    section: str
    needsGui: bool
    stagePicker: str | None


@dataclass(frozen=True)
class RemoteApi:
    protocol: int
    pipe: str
    ops: tuple[str, ...]


@dataclass(frozen=True)
class Manifest:
    app: str
    appVersion: str
    commonsVersion: str
    launchModes: tuple[LaunchMode, ...]
    macros: tuple[Macro, ...]
    remoteApi: RemoteApi
    # the settings schema as the automaton wrote it; the web form is generated from it
    remoteSettings: dict = field(default_factory=dict)

    def ToJson(self) -> dict:
        return {
            "app": self.app, "appVersion": self.appVersion, "commonsVersion": self.commonsVersion,
            "launchModes": [{"key": mode.key, "label": mode.label, "needsStage": mode.needsStage,
                             "endsInGame": mode.endsInGame} for mode in self.launchModes],
            "macros": [{"id": macro.macroId, "label": macro.label, "section": macro.section,
                        "needsGui": macro.needsGui, "stagePicker": macro.stagePicker} for macro in self.macros],
            "remoteOps": list(self.remoteApi.ops),
            "remoteSettings": self.remoteSettings,
        }


def _Text(raw: dict, key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str):
        raise ManifestError(f"{key} is missing or not text")
    return value


def _List(raw: dict, key: str) -> list:
    value = raw.get(key)
    if not isinstance(value, list):
        raise ManifestError(f"{key} is missing or not a list")
    return value


def _Mode(raw) -> LaunchMode:
    if not isinstance(raw, dict):
        raise ManifestError("a launch mode is not an object")
    return LaunchMode(_Text(raw, "key"), str(raw.get("label") or raw["key"]), bool(raw.get("needs_stage")),
                      bool(raw.get("ends_in_game")))


def _Macro(raw) -> Macro:
    if not isinstance(raw, dict):
        raise ManifestError("a macro is not an object")
    stagePicker = raw.get("stage_picker")
    return Macro(_Text(raw, "id"), str(raw.get("label") or raw["id"]), str(raw.get("section") or ""),
                 bool(raw.get("needs_gui")), stagePicker if isinstance(stagePicker, str) else None)


def _RemoteApi(raw) -> RemoteApi:
    if not isinstance(raw, dict):
        raise ManifestError("remote_api is missing")
    protocol = raw.get("protocol")
    if not isinstance(protocol, int):
        raise ManifestError("remote_api.protocol is missing")
    ops = _List(raw, "ops")
    return RemoteApi(protocol, _Text(raw, "pipe"), tuple(str(op) for op in ops))


def Parse(raw) -> Manifest:
    if not isinstance(raw, dict):
        raise ManifestError("not a JSON object")
    version = raw.get("manifest_version")
    if version not in SUPPORTED_VERSIONS:
        app = str(raw.get("app") or "This automaton")
        if isinstance(version, int) and (version > max(SUPPORTED_VERSIONS)):
            raise ManifestError(f"{app} is newer than this Automaton Manager. Update Automaton Manager.")
        raise ManifestError(f"{app} is outdated. Update it to the latest version.")
    settings = raw.get("remote_settings")
    return Manifest(
        app=_Text(raw, "app"), appVersion=_Text(raw, "app_version"), commonsVersion=_Text(raw, "commons_version"),
        launchModes=tuple(_Mode(mode) for mode in _List(raw, "launch_modes")),
        macros=tuple(_Macro(macro) for macro in _List(raw, "macros")),
        remoteApi=_RemoteApi(raw.get("remote_api")),
        remoteSettings=settings if isinstance(settings, dict) else {},
    )


def Load(path: Path) -> Manifest:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ManifestError(f"{path.name}: {error}") from error
    return Parse(raw)


def FindIn(dataDir: Path) -> Path:
    """The one manifest in an automaton's data folder."""
    found = sorted(dataDir.glob(f"*{FILE_SUFFIX}"))
    if not found:
        raise ManifestError(f"no manifest in {dataDir}")
    if len(found) > 1:
        raise ManifestError(f"more than one manifest in {dataDir}: {', '.join(path.name for path in found)}")
    return found[0]

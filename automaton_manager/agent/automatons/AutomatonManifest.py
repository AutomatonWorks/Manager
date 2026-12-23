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
# what the user reads: a manifest this manager cannot use always means one side is out of date
OUTDATED = "{app} is outdated. Update it to the latest version."
UNREADABLE = "{app} could not be read. Update it to the latest version."
NEWER = "{app} is newer than this Automaton Manager. Update Automaton Manager."


class ManifestError(Exception):
    pass


class ManifestMissing(ManifestError):
    """The data folder holds no manifest: the automaton never wrote one."""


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
class LockDef:
    lockId: str
    # "daily" | "weekly" | "cooldown": when the lock opens again, which the dashboard's warnings put in words
    reset: str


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
    locks: tuple[LockDef, ...] = ()
    # "owner/repo" on GitHub whose latest release carries <app>.exe; "" from an automaton older than the field
    releaseRepo: str = ""
    accountModes: tuple[str, ...] = ()

    def ToJson(self) -> dict:
        return {
            "app": self.app, "appVersion": self.appVersion, "commonsVersion": self.commonsVersion,
            "releaseRepo": self.releaseRepo,
            "accountModes": list(self.accountModes),
            "launchModes": [{"key": mode.key, "label": mode.label, "needsStage": mode.needsStage,
                             "endsInGame": mode.endsInGame} for mode in self.launchModes],
            "macros": [{"id": macro.macroId, "label": macro.label, "section": macro.section,
                        "needsGui": macro.needsGui, "stagePicker": macro.stagePicker} for macro in self.macros],
            "remoteOps": list(self.remoteApi.ops),
            "remoteSettings": self.remoteSettings,
            "locks": [{"id": lock.lockId, "reset": lock.reset} for lock in self.locks],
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


def _Lock(raw) -> LockDef:
    if not isinstance(raw, dict):
        raise ManifestError("a lock is not an object")
    return LockDef(_Text(raw, "id"), _Text(raw, "reset"))


def _RemoteApi(raw) -> RemoteApi:
    if not isinstance(raw, dict):
        raise ManifestError("remote_api is missing")
    protocol = raw.get("protocol")
    if not isinstance(protocol, int):
        raise ManifestError("remote_api.protocol is missing")
    ops = _List(raw, "ops")
    return RemoteApi(protocol, _Text(raw, "pipe"), tuple(str(op) for op in ops))


def Parse(raw, name: str = "This automaton") -> Manifest:
    """`name` stands in for the app's own name when the manifest is too broken to give it."""
    if not isinstance(raw, dict):
        raise ManifestError(UNREADABLE.format(app=name))
    app = str(raw.get("app") or name)
    version = raw.get("manifest_version")
    if version not in SUPPORTED_VERSIONS:
        if isinstance(version, int) and (version > max(SUPPORTED_VERSIONS)):
            raise ManifestError(NEWER.format(app=app))
        raise ManifestError(OUTDATED.format(app=app))
    try:
        return _Manifest(raw)
    except ManifestError as error:
        raise ManifestError(UNREADABLE.format(app=app)) from error


def _Manifest(raw: dict) -> Manifest:
    settings = raw.get("remote_settings")
    return Manifest(
        app=_Text(raw, "app"), appVersion=_Text(raw, "app_version"), commonsVersion=_Text(raw, "commons_version"),
        launchModes=tuple(_Mode(mode) for mode in _List(raw, "launch_modes")),
        macros=tuple(_Macro(macro) for macro in _List(raw, "macros")),
        remoteApi=_RemoteApi(raw.get("remote_api")),
        remoteSettings=settings if isinstance(settings, dict) else {},
        locks=tuple(_Lock(lock) for lock in _List(raw, "locks")),
        releaseRepo=str(raw.get("release_repo") or ""),
        accountModes=tuple(_List(raw, "account_modes")) if "account_modes" in raw else (),
    )


def Load(path: Path) -> Manifest:
    name = path.name.removesuffix(FILE_SUFFIX)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ManifestError(UNREADABLE.format(app=name)) from error
    return Parse(raw, name)


def FindIn(dataDir: Path) -> Path:
    """The automaton's manifest; when an old one was left beside it (a renamed app), the newest."""
    found = list(dataDir.glob(f"*{FILE_SUFFIX}"))
    if not found:
        raise ManifestMissing(f"no manifest in {dataDir}")
    return max(found, key=lambda path: path.stat().st_mtime)

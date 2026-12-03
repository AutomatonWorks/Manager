"""Fake automatons for the agent tests: a manifest on disk and a fake platform (pipe, processes) that records calls."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

PIPE = r"\\.\pipe\AutomatonWorks.Fake-Automaton.remote"


def ManifestJson(version: int = 5) -> dict:
    return {
        "manifest_version": version, "app": "Fake-Automaton", "app_version": "1.2.3", "commons_version": "2.52.0",
        "launch_modes": [{"key": "open_game", "label": "Open the game", "needs_stage": False, "ends_in_game": True},
                         {"key": "dailies", "label": "Do dailies", "needs_stage": False, "ends_in_game": False}],
        "macros": [{"id": "claim", "label": "Claim", "section": "Daily", "needs_gui": False, "stage_picker": None},
                   {"id": "fishing", "label": "Fishing", "section": "Fun", "needs_gui": True, "stage_picker": None},
                   {"id": "farm", "label": "Farm", "section": "Fun", "needs_gui": True, "stage_picker": "combat"},
                   {"id": "auto", "label": "Auto", "section": "Daily", "needs_gui": False,
                    "stage_picker": "interactive"}],
        "locks": [],
        "remote_settings": {"groups": [{"title": "Run", "fields": [{"key": "fast", "type": "bool"}]}]},
        "remote_api": {"protocol": 1, "pipe": PIPE,
                       "ops": ["accounts", "schema", "read", "write", "status", "launch", "macro"]},
    }


def InstallFake(folder: Path, manifest: dict | None = None) -> Path:
    """A fake automaton exe and its manifest in `folder`; returns the exe path."""
    folder.mkdir(parents=True, exist_ok=True)
    exe = folder / "Fake-Automaton.exe"
    exe.write_bytes(b"MZ")
    (folder / "Fake-Automaton.manifest.json").write_text(json.dumps(manifest or ManifestJson()), encoding="utf-8")
    return exe


class FakePlatform(SimpleNamespace):
    """`running` = the app is open (the pipe answers with `pipeReplies`); every call lands in `calls`."""

    def __init__(self, running: bool = False) -> None:
        super().__init__(running=running, calls=[], pipeReplies={})

    def SendRequest(self, pipeName, request, timeoutMs=5000):
        self.calls.append(("pipe", pipeName, request))
        if not self.running:
            return None
        return self.pipeReplies.get(request["op"], {"ok": True, "state": "idle", "run": None, "lastEnd": None})

    def ExportManifest(self, exe, timeoutSeconds=60):
        self.calls.append(("export", exe))

    def StartRun(self, exe, kind, target, runId, pick=None):
        self.calls.append(("start", exe, kind, target, runId, pick))
        return 4242

    def SettingsCli(self, exe, request, timeoutSeconds=60):
        self.calls.append(("cli", exe, request))
        return {"ok": True, "applied": "now"}

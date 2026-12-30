"""Starts an automaton's exe for the manager: the one-shot settings CLI, the manifest export and a run.

The settings CLI and the manifest export never open the game, so they run unelevated (UnelevatedProcess). A run
inherits the agent's elevation, which the automaton needs to send input to the elevated game.
Arguments are always passed as a list, never through a shell.
"""

from __future__ import annotations

import json
import re
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path

from automaton_manager.agent.windows import UnelevatedProcess
from automaton_manager.shared import RunAccount, StagePick

SETTINGS_ARG = "--remote-settings"
EXPORT_MANIFEST_ARG = "--export-manifest"
RUN_ARGS = {"launch": "--remote-launch", "macro": "--remote-macro"}
PICK_ARG = "--remote-pick"
IGNORE_LOCKS_ARG = "--remote-ignore-locks"
CONFIRM_LOGIN_ARG = "--remote-confirm-login"
RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
DEFAULT_TIMEOUT_SECONDS = 60


class CliError(Exception):
    pass


def RemoteSettingsCli(exe: str, request: dict, timeoutSeconds: float = DEFAULT_TIMEOUT_SECONDS) -> dict:
    exePath = _CheckedExe(exe)
    # Not TemporaryDirectory: since Python 3.13, mkdtemp's 0o700 on Windows is an ACL for the owner, and an
    # elevated agent's objects are owned by Administrators, which the unelevated CLI cannot use. A plain mkdir
    # inherits the user's TEMP ACL instead.
    folder = Path(tempfile.gettempdir()) / f"automaton-settings-{secrets.token_hex(8)}"
    folder.mkdir()
    try:
        requestFile = folder / "request.json"
        replyFile = folder / "reply.json"
        requestFile.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        exitCode = UnelevatedProcess.Run([str(exePath), SETTINGS_ARG, str(requestFile), str(replyFile)],
                                         cwd=str(exePath.parent), timeoutSeconds=timeoutSeconds)
        if not replyFile.is_file():
            raise CliError(f"{exePath.name} wrote no reply (exit code {exitCode})")
        try:
            reply = json.loads(replyFile.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, ValueError) as error:
            raise CliError(f"{exePath.name} wrote a reply that is not JSON (exit code {exitCode})") from error
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    if not isinstance(reply, dict):
        raise CliError(f"{exePath.name} wrote a reply that is not a JSON object (exit code {exitCode})")
    return reply


def ExportManifest(exe: str, timeoutSeconds: float = DEFAULT_TIMEOUT_SECONDS) -> None:
    exePath = _CheckedExe(exe)
    UnelevatedProcess.Run([str(exePath), EXPORT_MANIFEST_ARG], cwd=str(exePath.parent), timeoutSeconds=timeoutSeconds)


def StartRun(exe: str, kind: str, target: str, runId: str, pick: dict[str, int] | None = None,
             ignoreLocks: bool = False, account: str | None = None, confirmLogin: bool = False,
             waitForUser: bool = False) -> int:
    """Starts the automaton detached for a launch mode or a macro; returns its pid. A stage pick rides after the
    macro's run id as --remote-pick; ignoreLocks adds --remote-ignore-locks last (every lock open for this run)."""
    exePath = _CheckedExe(exe)
    if kind not in RUN_ARGS:
        raise ValueError(f"unknown run kind: {kind!r}")
    for label, value in (("target", target), ("run id", runId)):
        if not RUN_ID_PATTERN.fullmatch(value):
            raise ValueError(f"invalid {label}: {value!r}")
    pickArgs = []
    if pick is not None:
        if kind != "macro":
            raise ValueError("invalid pick: only a macro takes one")
        pickArgs = [PICK_ARG, StagePick.ToArgument(pick)]
    if account is not None:
        RunAccount.Target({"account": account}, kind == "launch")
        pickArgs = ["--remote-account", account, *((CONFIRM_LOGIN_ARG,) if confirmLogin else ())]
    if waitForUser:
        pickArgs.append("--remote-wait-for-user")
    lockArgs = [IGNORE_LOCKS_ARG] if ignoreLocks else []
    process = subprocess.Popen(
        [str(exePath), RUN_ARGS[kind], target, runId, *pickArgs, *lockArgs], cwd=str(exePath.parent),
        creationflags=(subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return process.pid


def StartPlain(exe: str) -> int:
    """Starts the automaton with no remote run, beside a game that is already open: it only arms its hotkeys."""
    exePath = _CheckedExe(exe)
    process = subprocess.Popen(
        [str(exePath)], cwd=str(exePath.parent),
        creationflags=(subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return process.pid


def _CheckedExe(exe: str) -> Path:
    exePath = Path(exe)
    if (not exePath.is_absolute()) or (exePath.suffix.lower() != ".exe") or (not exePath.is_file()):
        raise ValueError(f"not an absolute path to an existing .exe: {exe!r}")
    return exePath

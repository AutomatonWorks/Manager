"""Toolchain: what build.py and run.py need besides Python (uv, Node.js, pnpm), installed when it is missing.

winget installs uv and Node.js (Node's installer asks for admin rights once); npm installs pnpm at the version that
web/package.json pins. Stdlib only: build.py uses it before the .venv exists.

A tool installed a moment ago is not on this process's PATH, nor on that of a VS Code opened before the install, so a
tool not found is looked for again with PATH re-read from the registry.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import winreg
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_JSON = ROOT / "web" / "package.json"
WINGET_FLAGS = ["--exact", "--silent", "--accept-package-agreements", "--accept-source-agreements"]
ENVIRONMENT_KEYS = (
    (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
    (winreg.HKEY_CURRENT_USER, "Environment"),
)


def _RegistryPath(hive: int, key: str) -> list[str]:
    try:
        with winreg.OpenKey(hive, key) as handle:
            value, _kind = winreg.QueryValueEx(handle, "Path")
    except FileNotFoundError:
        return []
    return [os.path.expandvars(entry) for entry in value.split(";") if entry]


def _AppendToPath(entries: list[str]) -> None:
    current = os.environ.get("PATH", "").split(os.pathsep)
    added = [entry for entry in entries if entry not in current]
    os.environ["PATH"] = os.pathsep.join([*current, *added])


def _RefreshPath() -> None:
    """Appended, so the .venv's Scripts folder stays first."""
    _AppendToPath([entry for hive, key in ENVIRONMENT_KEYS for entry in _RegistryPath(hive, key)])


def _Found(tool: str) -> bool:
    if shutil.which(tool) is None:
        _RefreshPath()
    return shutil.which(tool) is not None


def _Require(tool: str, name: str) -> None:
    if not _Found(tool):
        raise SystemExit(f"{name} was installed, but {tool} is still not on PATH; restart VS Code and try again")


def _Install(command: list[str], name: str) -> None:
    exitCode = subprocess.run(command, check=False).returncode
    if exitCode != 0:
        raise SystemExit(f"installing {name} failed with exit code {exitCode}: {' '.join(command)}")


def _WingetInstall(packageId: str, name: str) -> None:
    if shutil.which("winget") is None:
        raise SystemExit(f"{name} is missing and winget is not available to install it; install {name} by hand")
    print(f"{name} not found, installing it with winget...", flush=True)
    _Install(["winget", "install", "--id", packageId, *WINGET_FLAGS], name)


def EnsureUv() -> str:
    """Returns uv's path."""
    if not _Found("uv"):
        _WingetInstall("astral-sh.uv", "uv")
        _Require("uv", "uv")
    return shutil.which("uv")


def EnsurePnpm() -> None:
    if _Found("pnpm"):
        return
    if not _Found("npm"):
        _WingetInstall("OpenJS.NodeJS.LTS", "Node.js")
        _Require("npm", "Node.js")
    npm = shutil.which("npm")
    # npm's global folder is on PATH only when Node's own installer put it there
    globalPrefix = subprocess.run([npm, "prefix", "-g"], capture_output=True, text=True, check=False).stdout.strip()
    _AppendToPath([globalPrefix])
    if shutil.which("pnpm") is not None:
        return
    pinned = json.loads(PACKAGE_JSON.read_text(encoding="utf-8"))["packageManager"]
    print(f"pnpm not found, installing {pinned} with npm...", flush=True)
    _Install([npm, "install", "--global", pinned], "pnpm")
    _Require("pnpm", "pnpm")

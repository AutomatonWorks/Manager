"""WebBuild: pnpm install and pnpm build of web/ into automaton_manager/webui, which the manager serves (build.py and run.py)."""

from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from BuildConsole import RunQuiet
from PyInstallerProgress import WEB_BUILD_STEP, WEB_INSTALL_STEP
from Toolchain import EnsurePnpm

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
WEBUI = ROOT / "automaton_manager" / "webui"
# Vite cannot build from a path with "#" in it, so such a checkout builds the web app in a copy here
# Not in TEMP on Windows: its cleanup deletes package links that pnpm still counts as installed
WEB_MIRROR = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "automaton-manager-web"
MIRROR_SKIP = ("node_modules", "test-results", "playwright-report")


def _Run(command: list[str], cwd: Path) -> None:
    executable = shutil.which(command[0])
    if executable is None:
        raise SystemExit(f"{command[0]} not found on PATH")
    exitCode = RunQuiet([executable, *command[1:]], cwd)
    if exitCode != 0:
        raise SystemExit(f"{' '.join(command)} failed with exit code {exitCode}")


def _RefreshMirror() -> Path:
    """Copies web/ and automaton_manager/VERSION to the mirror; node_modules stays, so pnpm install is quick."""
    mirrorWeb = WEB_MIRROR / "web"
    if mirrorWeb.is_dir():
        for entry in mirrorWeb.iterdir():
            if entry.name == "node_modules":
                continue
            if entry.is_dir():
                shutil.rmtree(entry)
            else:
                entry.unlink()
    shutil.copytree(WEB, mirrorWeb, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*MIRROR_SKIP))
    (WEB_MIRROR / "automaton_manager").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "automaton_manager" / "VERSION", WEB_MIRROR / "automaton_manager" / "VERSION")
    return mirrorWeb


def BuildWeb(onStep: Callable[[str], None]) -> None:
    """Raises SystemExit with the reason when pnpm cannot be installed or fails."""
    EnsurePnpm()
    mirrored = "#" in str(ROOT)
    webDir = _RefreshMirror() if mirrored else WEB
    onStep(WEB_INSTALL_STEP)
    _Run(["pnpm", "install", "--frozen-lockfile"], webDir)
    onStep(WEB_BUILD_STEP)
    _Run(["pnpm", "build"], webDir)
    if mirrored:
        shutil.rmtree(WEBUI, ignore_errors=True)
        shutil.copytree(WEB_MIRROR / "automaton_manager" / "webui", WEBUI)

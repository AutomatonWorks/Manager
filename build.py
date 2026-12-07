"""Builds the web app and the Windows client exe: python build.py [--console] [--no-admin] [--no-prompt]
(the VS Code extension's Compile).

Any Python can start it: it re-runs itself inside the project's .venv. It needs pnpm and uv on PATH. The exe lands in
.compiled/ (scripts/BuildExe.py); after a successful build a dialog offers to run it or open its folder, unless
--no-prompt.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Read by the VS Code extension: the exe is .compiled/<APP_NAME>.exe
APP_NAME = "AutomatonManager"
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
from BuildConsole import CYAN, GREEN, RED, BuildTimer, Colored, RunQuiet, StepProgress
from PyInstallerProgress import COMPILE_STEPS, WEB_BUILD_STEP, WEB_INSTALL_STEP

VENV_PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
WEB = ROOT / "web"
WEBUI = ROOT / "src" / "webui"
EXE = ROOT / ".compiled" / f"{APP_NAME}.exe"
# Vite cannot build from a path with "#" in it, so such a checkout builds the web app in a copy here
WEB_MIRROR = Path(tempfile.gettempdir()) / "automaton-manager-web"
MIRROR_SKIP = ("node_modules", "test-results", "playwright-report")


def _Run(command: list[str], cwd: Path) -> None:
    executable = shutil.which(command[0])
    if executable is None:
        raise SystemExit(f"{command[0]} not found on PATH")
    exitCode = RunQuiet([executable, *command[1:]], cwd)
    if exitCode != 0:
        raise SystemExit(f"{' '.join(command)} failed with exit code {exitCode}")


def _RefreshMirror() -> Path:
    """Copies web/ and src/VERSION to the mirror; node_modules stays, so pnpm install is quick."""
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
    (WEB_MIRROR / "src").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "src" / "VERSION", WEB_MIRROR / "src" / "VERSION")
    return mirrorWeb


def _BuildWeb(progress: StepProgress) -> None:
    """pnpm build writes ../src/webui, which the exe serves in standalone mode."""
    mirrored = "#" in str(ROOT)
    webDir = _RefreshMirror() if mirrored else WEB
    progress.Next(WEB_INSTALL_STEP)
    _Run(["pnpm", "install", "--frozen-lockfile"], webDir)
    progress.Next(WEB_BUILD_STEP)
    _Run(["pnpm", "build"], webDir)
    if mirrored:
        shutil.rmtree(WEBUI, ignore_errors=True)
        shutil.copytree(WEB_MIRROR / "src" / "webui", WEBUI)


def _BuildExe(exeArguments: list[str], timer: BuildTimer) -> int:
    # --no-sync: a client started from the .venv keeps its files open and a sync would fail on them
    uv = shutil.which("uv")
    if uv is None:
        raise SystemExit("uv not found on PATH")
    command = [uv, "run", "--no-sync", "--quiet", "--with", "pyinstaller", "python", "scripts/BuildExe.py",
               *exeArguments]
    return subprocess.run(command, cwd=ROOT, check=False, env=timer.ChildEnvironment()).returncode


def _OfferAfterBuild(duration: str) -> None:
    from PySide6.QtWidgets import QApplication, QMessageBox

    app = QApplication.instance() or QApplication([])
    box = QMessageBox()
    box.setWindowTitle("Build Success")
    box.setIcon(QMessageBox.Icon.Information)
    box.setText(f"Build successfully completed in {duration}.")
    box.setInformativeText(f"Output:\n{EXE}")
    runButton = box.addButton(f"Run {APP_NAME}", QMessageBox.ButtonRole.AcceptRole)
    folderButton = box.addButton("Open folder", QMessageBox.ButtonRole.ActionRole)
    box.addButton("Exit", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(runButton)
    box.exec()
    app.processEvents()
    if box.clickedButton() is runButton:
        # ShellExecute, so the exe's UAC manifest gets its prompt
        os.startfile(EXE, cwd=EXE.parent)
    elif box.clickedButton() is folderButton:
        os.startfile(EXE.parent)


def Main() -> int:
    parser = argparse.ArgumentParser(description="Build the web app and AutomatonManager.exe.")
    parser.add_argument("--no-prompt", dest="noPrompt", action="store_true",
                        help="do not offer to run the exe or open its folder after the build")
    options, exeArguments = parser.parse_known_args()
    timer = BuildTimer()
    print(Colored(f"Building {APP_NAME}...", CYAN), flush=True)
    try:
        _BuildWeb(StepProgress(COMPILE_STEPS, timer))
    except SystemExit as failure:
        print(Colored(f"Build FAILED after {timer.Elapsed()}: {failure.code}", RED), file=sys.stderr)
        return 1
    exitCode = _BuildExe(exeArguments, timer)
    if exitCode != 0:
        print(Colored(f"Build FAILED after {timer.Elapsed()} with exit code {exitCode}", RED), file=sys.stderr)
        return exitCode
    duration = timer.Elapsed()
    print(Colored(f"Build succeeded in {duration}: {EXE}", GREEN))
    if not options.noPrompt:
        _OfferAfterBuild(duration)
    return 0


if __name__ == "__main__":
    if Path(sys.executable).resolve() != VENV_PYTHON.resolve():
        if not VENV_PYTHON.is_file():
            print(f"{VENV_PYTHON} not found, creating the .venv (uv sync)")
            synced = subprocess.run(["uv", "sync"], check=False, cwd=ROOT)
            if synced.returncode != 0:
                raise SystemExit(synced.returncode)
        raise SystemExit(subprocess.run([str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]],
                                        check=False, cwd=ROOT).returncode)
    raise SystemExit(Main())

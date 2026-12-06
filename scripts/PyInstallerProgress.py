"""PyInstallerProgress: the Compile steps, and PyInstaller's log turned into them (the games' BuildProgress).

PyInstaller's INFO lines only advance the steps; its warnings and errors still show, and on a failure the lines held
back are printed too.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from BuildConsole import RED, YELLOW, Colored, StepProgress

WEB_INSTALL_STEP = "Installing the web app's packages"
WEB_BUILD_STEP = "Building the web app"
PREPARE_STEP = "Preparing the sources"
# (step, start of the PyInstaller INFO message that begins it), in build order. PYZ, PKG and EXE log "checking" even
# when they are up to date and PyInstaller skips rebuilding them.
PYINSTALLER_STEPS = (
    ("Analyzing the standard library", "Initializing module dependency graph"),
    ("Following the imports", "Caching module dependency graph"),
    ("Running module hooks", "Processing module hooks (post-graph stage)"),
    ("Collecting DLLs", "Looking for dynamic libraries"),
    ("Packing Python modules", "checking PYZ"),
    ("Packing the archive", "checking PKG"),
    ("Writing the exe", "checking EXE"),
)
COMPILE_STEPS = [WEB_INSTALL_STEP, WEB_BUILD_STEP, PREPARE_STEP, *(step for step, _marker in PYINSTALLER_STEPS)]
LOG_LINE = re.compile(r"^\d+ (DEBUG|INFO|WARNING|ERROR|CRITICAL): (.*)$")
SHOWN_LEVELS = {"WARNING": YELLOW, "ERROR": RED, "CRITICAL": RED}


class _LogReader:
    """Follows PyInstaller's output line by line; a line without a level belongs to the record above it."""

    def __init__(self, progress: StepProgress) -> None:
        self.progress = progress
        self.markers = dict(PYINSTALLER_STEPS)
        self.color: str | None = None
        self.heldBack: list[str] = []

    def _Advance(self, message: str) -> None:
        step = self.progress.Upcoming()
        marker = self.markers.get(step) if step is not None else None
        if (marker is not None) and message.startswith(marker):
            self.progress.Next(step)

    def Read(self, line: str) -> None:
        match = LOG_LINE.match(line)
        if match is not None:
            level, message = match.groups()
            self.color = SHOWN_LEVELS.get(level)
            if self.color is None:
                self._Advance(message)
        if self.color is not None:
            print(Colored(line, self.color), flush=True)
        else:
            self.heldBack.append(line)


def RunPyInstaller(command: list[str], cwd: Path, progress: StepProgress) -> int:
    reader = _LogReader(progress)
    environment = {**progress.timer.ChildEnvironment(), "PYTHONUNBUFFERED": "1"}
    with subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding="utf-8", errors="replace", env=environment) as process:
        for line in process.stdout:
            reader.Read(line.rstrip("\r\n"))
    if process.returncode != 0:
        print("\n".join(reader.heldBack), flush=True)
    return process.returncode

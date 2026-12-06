"""BuildConsole: the quiet, colored terminal output of build.py and deploy.py (the games' compiler look).

Each step prints one line with a progress bar; a command's own output only shows its warnings, or all of it when the
command fails.
"""

from __future__ import annotations

import os
import re
import subprocess
import time
from typing import IO

RESET = "\x1b[0m"
RED = "\x1b[31m"
GREEN = "\x1b[32m"
YELLOW = "\x1b[33m"
CYAN = "\x1b[36m"
BAR_WIDTH = 20
WARNING_LINE = re.compile(r"\bwarn(ing)?\b|\(!\)", re.IGNORECASE)
# build.py hands its start time to scripts/BuildExe.py, so the elapsed time runs across both
STARTED_AT_VARIABLE = "AUTOMATON_BUILD_STARTED_AT"


def Colored(text: str, color: str) -> str:
    return f"{color}{text}{RESET}"


def Duration(seconds: float) -> str:
    minutes, rest = divmod(round(seconds), 60)
    if minutes > 0:
        return f"{minutes}m {rest}s"
    return f"{rest}s"


class BuildTimer:
    def __init__(self) -> None:
        inherited = os.environ.get(STARTED_AT_VARIABLE)
        self.startedAt = float(inherited) if inherited else time.time()

    def Elapsed(self) -> str:
        return Duration(time.time() - self.startedAt)

    def ChildEnvironment(self) -> dict[str, str]:
        return {**os.environ, STARTED_AT_VARIABLE: str(self.startedAt)}


class StepProgress:
    """Numbered steps; Next prints the bar for the step that begins."""

    def __init__(self, steps: list[str], timer: BuildTimer) -> None:
        self.steps = steps
        self.timer = timer
        self.done = 0

    def Next(self, step: str) -> None:
        self.done = self.steps.index(step) + 1
        total = len(self.steps)
        filled = (BAR_WIDTH * (self.done - 1)) // total
        bar = ("#" * filled) + ("-" * (BAR_WIDTH - filled))
        print(f"{Colored(f'[{bar}]', CYAN)} {self.done}/{total} {step} ({self.timer.Elapsed()})", flush=True)

    def Upcoming(self) -> str | None:
        if self.done >= len(self.steps):
            return None
        return self.steps[self.done]


def PrintWarnings(output: str) -> None:
    for line in output.splitlines():
        if WARNING_LINE.search(line):
            print(Colored(line, YELLOW), flush=True)


def RunQuiet(command: list[str], cwd: str | os.PathLike | None = None, stdin: IO[bytes] | None = None) -> int:
    """Runs the command with its output held back: its warnings show on success, everything on failure."""
    result = subprocess.run(command, cwd=cwd, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            check=False, encoding="utf-8", errors="replace")
    if result.returncode == 0:
        PrintWarnings(result.stdout)
    else:
        print(Colored(result.stdout.rstrip(), RED), flush=True)
    return result.returncode

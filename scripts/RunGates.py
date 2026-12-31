"""Runs every gate of CI on this PC, from the repo root: `uv run python scripts/RunGates.py` (`--no-e2e` leaves e2e out).

With WSL the e2e tests run on Linux too, where CI runs them: text and scrolling differ from Windows.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

from LinuxE2e import HasLinux
from WebBuild import ROOT, WEB, WEB_MIRROR, BuildWeb

# beside pytest, which has processes of its own
STATIC_AT_ONCE = 4


class Gate(NamedTuple):
    name: str
    command: list[str]
    folder: Path = ROOT


def _Python(name: str, *arguments: str) -> Gate:
    return Gate(name, [sys.executable, *arguments])


def _Pnpm(name: str, script: str, folder: Path = WEB) -> Gate:
    return Gate(name, [shutil.which("pnpm") or "pnpm", "run", script], folder)


def _StaticGates() -> list[Gate]:
    # Vitest fails in a path with "#" in it; BuildWeb has just refreshed the copy it builds from
    unitFolder = (WEB_MIRROR / "web") if ("#" in str(ROOT)) else WEB
    return [
        _Pnpm("web lint", "lint"),
        _Pnpm("web types", "check"),
        _Python("names", "-m", "pylint", "automaton_manager", "tests", "scripts", "--disable=all",
                "--enable=invalid-name"),
        _Pnpm("web tests", "test", unitFolder),
        _Python("lint", "-m", "ruff", "check"),
        _Python("sizes", "scripts/CheckSizes.py"),
        _Python("complexity", "scripts/CheckComplexity.py"),
    ]


def _Passes(gate: Gate) -> bool:
    start = time.monotonic()
    result = subprocess.run(gate.command, cwd=gate.folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", check=False)
    passed = result.returncode == 0
    report = f"{'ok    ' if passed else 'FAILED'} {gate.name} ({time.monotonic() - start:.1f} s)"
    print(report if passed else f"{report}\n{result.stdout}", flush=True)
    return passed


def Main() -> int:
    # redirected output is not UTF-8 on Windows, and Playwright's reports need it
    sys.stdout.reconfigure(encoding="utf-8")
    start = time.monotonic()
    BuildWeb(lambda step: None)
    with ThreadPoolExecutor(STATIC_AT_ONCE) as static, ThreadPoolExecutor(1) as tests:
        pytestPassed = tests.submit(_Passes, _Python("pytest", "-m", "pytest", "-q"))
        results = list(static.map(_Passes, _StaticGates()))
        results.append(pytestPassed.result())
    # alone: its specs have timeouts that a busy PC could miss
    if "--no-e2e" not in sys.argv[1:]:
        results.append(_Passes(_Pnpm("e2e", "e2e")))
        if HasLinux():
            results.append(_Passes(_Python("e2e on Linux", "scripts/LinuxE2e.py")))
        elif sys.platform == "win32":
            print("skipped e2e on Linux: it needs WSL", flush=True)
    print(f"{'All gates passed' if all(results) else 'Some gates FAILED'} in {time.monotonic() - start:.0f} s")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(Main())

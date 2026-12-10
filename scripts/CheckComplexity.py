"""Cognitive complexity gate for CI, run from the repo root: every Python function at most 20 (complexipy)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_COMPLEXITY = 20
ROOT = Path.cwd()
SCANNED = ("automaton_manager", "tests", "scripts")


def Main() -> int:
    scanned = [folder for folder in SCANNED if (ROOT / folder).is_dir()]
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "complexity.json"
        subprocess.run(
            ["complexipy", *scanned, "--max-complexity-allowed", "1000", "--output-format", "json",
             "--output", str(report), "--quiet"],
            cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        entries = json.loads(report.read_text(encoding="utf-8"))
    problems = [
        f"{entry['path']}:{entry['line_start']} {entry['function_name']}: "
        f"complexity {entry['complexity']} (max {MAX_COMPLEXITY})"
        for entry in entries if entry["complexity"] > MAX_COMPLEXITY
    ]
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(Main())

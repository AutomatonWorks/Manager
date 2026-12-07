"""Builds the dummy automaton and its game for Dummy mode: python tests/dummy/build_dummy.py

Both land in .compiled/dummy, beside the client exe, where the agent looks for them (agent/DummyRun.py). Also writes
DummyAutomaton.conf there when it is missing: the game it opens, the launch mode a plain start runs and the [Dummy]
knobs DummyAutomaton.py lists. Rebuild after changing either script. Needs uv on PATH.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from BuildConsole import CYAN, GREEN, RED, Colored, RunQuiet

HERE = Path(__file__).resolve().parent
DIST = ROOT / ".compiled" / "dummy"
WORK = ROOT / "build" / "dummy"
SCRIPTS = ("DummyAutomaton.py", "DummyGame.py")
CONF_TEXT = """[General]
game_exe={game}
launchMode=run

[Dummy]
run_seconds=5
end_status=completed
write_status=1
log_stop_after=0
skip_game=0
"""


def _Build(script: str) -> int:
    uv = shutil.which("uv")
    if uv is None:
        raise SystemExit("uv not found on PATH")
    command = [uv, "run", "--no-sync", "--quiet", "--with", "pyinstaller", "python", "-m", "PyInstaller",
               "--noconfirm", "--onefile", "--noconsole", "--distpath", str(DIST), "--workpath", str(WORK),
               "--specpath", str(WORK), "--paths", str(HERE), str(HERE / script)]
    return RunQuiet(command, ROOT)


def Main() -> int:
    for script in SCRIPTS:
        print(Colored(f"Building {script}...", CYAN), flush=True)
        if _Build(script) != 0:
            print(Colored(f"Building {script} FAILED", RED), file=sys.stderr)
            return 1
    conf = DIST / "DummyAutomaton.conf"
    if not conf.is_file():
        conf.write_text(CONF_TEXT.format(game=DIST / "DummyGame.exe"), encoding="utf-8")
    print(Colored(f"Dummy built in {DIST}", GREEN))
    return 0


if __name__ == "__main__":
    raise SystemExit(Main())

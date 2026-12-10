"""Runs the desktop client from source, like the exe with no arguments (the VS Code extension's Run). It builds the
web app first (automaton_manager/webui is gitignored), so the dashboard it serves matches the checkout.

Extra arguments pick another mode: python run.py serve --port 8421
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from WebBuild import BuildWeb

from automaton_manager.Main import Main

if __name__ == "__main__":
    BuildWeb(lambda step: print(f"{step}...", flush=True))
    raise SystemExit(Main(sys.argv[1:] or ["desktop"]))

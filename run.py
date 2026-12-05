"""Runs the desktop client from source, like the exe with no arguments (the VS Code extension's Run).

Extra arguments pick another mode: python run.py serve --port 8421
"""

import sys

from automaton_manager.Main import Main

if __name__ == "__main__":
    raise SystemExit(Main(sys.argv[1:] or ["desktop"]))

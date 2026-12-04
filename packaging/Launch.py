"""The exe's entry point: with no arguments it opens the desktop client, like Ultra's exe opened its window."""

import sys

from automaton_manager.Main import Main

raise SystemExit(Main(sys.argv[1:] or ["desktop"]))

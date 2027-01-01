"""Removes the _MEI folders that earlier runs of the exe left in the temp folder. PyInstaller's launcher process unpacks
the exe into one at each start and deletes it on exit, which a killed launcher never does."""

from __future__ import annotations

import logging
import re
import shutil
import sys
import threading
from collections.abc import Callable
from pathlib import Path

# PyInstaller names it after the launcher's pid, in hex, plus a number
FOLDER_NAME = re.compile(r"_MEI([0-9a-f]{8})\d+")
# other programs' exes unpack there too: only a folder with this package in it is ours
OWN_PACKAGE = "automaton_manager"

type ListProcesses = Callable[[], list[tuple[int, int, str]]]

log = logging.getLogger("automaton_manager.desktop")


def Abandoned(tempDir: Path, listProcesses: ListProcesses) -> list[Path]:
    launchers = {}
    for folder in tempDir.glob("_MEI*"):
        match = FOLDER_NAME.fullmatch(folder.name)
        if match and not folder.is_junction() and (folder / OWN_PACKAGE).is_dir():
            launchers[folder] = int(match[1], 16)
    # listed after the folders, so the launcher of each one still in use is in it
    inUse = set()
    for pid, parent, _name in listProcesses():
        # the parent too: the app can outlive its launcher
        inUse.update((pid, parent))
    return [folder for folder, launcher in launchers.items() if launcher not in inUse]


def RemoveAbandoned(tempDir: Path, listProcesses: ListProcesses) -> None:
    for folder in Abandoned(tempDir, listProcesses):
        shutil.rmtree(folder, ignore_errors=True)
        log.debug("removed %s, left by an earlier run", folder)


def RemoveInBackground() -> None:
    unpacked = getattr(sys, "_MEIPASS", None)
    if unpacked is None:
        return
    from automaton_manager.agent.windows import Processes

    threading.Thread(target=RemoveAbandoned, args=(Path(unpacked).parent, Processes.Snapshot),
                     name="manager-unpacked-cleanup", daemon=True).start()

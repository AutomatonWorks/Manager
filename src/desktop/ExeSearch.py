"""Finding an automaton's exe for "+ Add automaton": the exe of a running automaton first, then every fixed drive
through its NTFS index (desktop.windows.NtfsIndex, handed in as `indexSearch`), and a walk of the drive only when
its index cannot be read. No Qt and no Windows calls here: the window runs Search on a worker thread.
"""

from __future__ import annotations

import logging
import os
import string
from collections.abc import Callable, Iterable
from pathlib import Path

# the game's name as the dialog offers it -> the automaton's exe (each automaton's build.py APP_NAME)
GAME_EXES = {"Genshin Impact": "Genshin-Automaton.exe", "Honkai: Star Rail": "HSR-Automaton.exe",
             "Zenless Zone Zero": "ZZZ-Automaton.exe"}
# folder names the walk never enters: system, caches, package trees and virtual environments
SKIPPED_NAMES = {"windows", "$recycle.bin", "system volume information", "$windows.~bt", "$windows.~ws",
                 "$winreagent", "recovery", "config.msi", "node_modules", ".git", ".hg", ".svn", ".venv", "venv",
                 "__pycache__", "site-packages", ".tox", ".cache", ".npm", ".pnpm-store", "temp"}
# folder paths the walk never enters, by how they end (casefolded, forward slashes)
SKIPPED_TAILS = ("/programdata/microsoft",)
# top folders of a drive whose files the index lists but are never an automaton to add
SKIPPED_DRIVE_FOLDERS = {"$recycle.bin", "system volume information"}
DRIVE_FIXED = 3

# (drive root, exe name, cancelled) -> the paths of the files with that name; OSError when the index can't be read
IndexSearch = Callable[[Path, str, Callable[[], bool]], list[Path]]

log = logging.getLogger("automaton_manager.desktop")


def _Skipped(folder: Path) -> bool:
    if folder.name.casefold() in SKIPPED_NAMES:
        return True
    return folder.as_posix().casefold().endswith(SKIPPED_TAILS)


def InSkippedDriveFolder(path: Path, root: Path) -> bool:
    """`path` sits in one of SKIPPED_DRIVE_FOLDERS right under the drive `root`."""
    parts = path.parts
    depth = len(root.parts)
    return (len(parts) > depth) and (parts[depth].casefold() in SKIPPED_DRIVE_FOLDERS)


def _Key(path: Path) -> str:
    return os.path.normcase(os.path.abspath(path))


class _Found:
    """The hits in the order found, each once, leaving out the exes the window already lists."""

    def __init__(self, known: Iterable[str]) -> None:
        self._seen = {_Key(Path(path)) for path in known}
        self.paths: list[Path] = []

    def Add(self, path: Path) -> None:
        key = _Key(path)
        if (key not in self._seen) and path.is_file():
            self._seen.add(key)
            self.paths.append(path)


def FixedDrives() -> list[Path]:
    """The roots of every fixed (local) drive."""
    import ctypes

    kernel32 = ctypes.windll.kernel32
    mask = kernel32.GetLogicalDrives()
    roots = [Path(f"{letter}:\\") for index, letter in enumerate(string.ascii_uppercase) if (mask >> index) & 1]
    return [root for root in roots if kernel32.GetDriveTypeW(str(root)) == DRIVE_FIXED]


def _Walk(root: Path, exeName: str, found: _Found, cancelled: Callable[[], bool]) -> None:
    """Every folder under `root` but the skipped ones; stops once `cancelled` says so."""
    target = exeName.casefold()
    for folder, subfolders, files in os.walk(root, onerror=lambda _error: None):
        if cancelled():
            return
        here = Path(folder)
        subfolders[:] = [name for name in subfolders if not _Skipped(here / name)]
        for name in files:
            if name.casefold() == target:
                found.Add(here / name)


def Search(exeName: str, running: Iterable[str], roots: Iterable[Path], known: Iterable[str],
           cancelled: Callable[[], bool], indexSearch: IndexSearch) -> list[Path]:
    """`running`: exe paths of live processes with that name, which come first. Each drive in `roots` is read
    through `indexSearch`, or walked when that raises OSError (not elevated, not NTFS, access denied)."""
    found = _Found(known)
    for path in running:
        found.Add(Path(path))
    for root in roots:
        if cancelled():
            break
        try:
            hits = indexSearch(root, exeName, cancelled)
        except OSError as error:
            log.info("No NTFS index for %s (%s), walking it", root, error)
            _Walk(root, exeName, found, cancelled)
            continue
        for path in hits:
            if not InSkippedDriveFolder(path, root):
                found.Add(path)
    return found.paths

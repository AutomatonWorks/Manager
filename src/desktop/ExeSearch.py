"""Finding an automaton's exe for "+ Add automaton": the exe of a running automaton first, then a shallow look through
the folders people unpack downloads to, and only when that finds nothing a walk of every fixed drive. No Qt here: the
window runs DeepSearch on a worker thread and shows the folder it reports.
"""

from __future__ import annotations

import os
import string
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

# the game's name as the dialog offers it -> the automaton's exe (each automaton's build.py APP_NAME)
GAME_EXES = {"Genshin Impact": "Genshin-Automaton.exe", "Honkai: Star Rail": "HSR-Automaton.exe",
             "Zenless Zone Zero": "ZZZ-Automaton.exe"}
# folder names never worth entering: system, caches, package trees and virtual environments
SKIPPED_NAMES = {"windows", "$recycle.bin", "system volume information", "$windows.~bt", "$windows.~ws",
                 "$winreagent", "recovery", "config.msi", "node_modules", ".git", ".hg", ".svn", ".venv", "venv",
                 "__pycache__", "site-packages", ".tox", ".cache", ".npm", ".pnpm-store", "temp"}
# folder paths never worth entering, by how they end (casefolded, forward slashes)
SKIPPED_TAILS = ("/programdata/microsoft",)
DRIVE_FIXED = 3


def _Skipped(folder: Path) -> bool:
    if folder.name.casefold() in SKIPPED_NAMES:
        return True
    return folder.as_posix().casefold().endswith(SKIPPED_TAILS)


def _Key(path: Path) -> str:
    return os.path.normcase(os.path.abspath(path))


def QuickFolders(environ: Mapping[str, str], home: Path) -> list[tuple[Path, int]]:
    """(folder, how many levels down to look) for the quick search, in the order they are searched."""
    folders = [(home / "Desktop", 3), (home / "Downloads", 3), (home / "Documents", 3), (home, 1)]
    for variable, depth in (("ProgramFiles", 3), ("ProgramFiles(x86)", 3)):
        if environ.get(variable):
            folders.append((Path(environ[variable]), depth))
    if environ.get("LOCALAPPDATA"):
        folders.append((Path(environ["LOCALAPPDATA"]) / "Programs", 3))
    for variable in ("APPDATA", "LOCALAPPDATA"):
        if environ.get(variable):
            folders.append((Path(environ[variable]), 2))
    return folders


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


def _Look(folder: Path, exeName: str, depth: int, found: _Found) -> None:
    """`depth` levels below `folder`, an unreadable folder is just skipped."""
    target = exeName.casefold()
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return
    for entry in entries:
        try:
            if entry.is_file() and (entry.name.casefold() == target):
                found.Add(Path(entry.path))
            elif (depth > 1) and entry.is_dir(follow_symlinks=False) and not _Skipped(Path(entry.path)):
                _Look(Path(entry.path), exeName, depth - 1, found)
        except OSError:
            continue


def QuickSearch(exeName: str, running: Iterable[str], folders: list[tuple[Path, int]],
                known: Iterable[str]) -> list[Path]:
    """`running`: exe paths of live processes with that name, which come first."""
    found = _Found(known)
    for path in running:
        found.Add(Path(path))
    for folder, depth in folders:
        _Look(folder, exeName, depth, found)
    return found.paths


def FixedDrives() -> list[Path]:
    """The roots of every fixed (local) drive."""
    import ctypes

    kernel32 = ctypes.windll.kernel32
    mask = kernel32.GetLogicalDrives()
    roots = [Path(f"{letter}:\\") for index, letter in enumerate(string.ascii_uppercase) if (mask >> index) & 1]
    return [root for root in roots if kernel32.GetDriveTypeW(str(root)) == DRIVE_FIXED]


def DeepSearch(exeName: str, roots: Iterable[Path], known: Iterable[str], onFolder: Callable[[Path], None],
               cancelled: Callable[[], bool]) -> list[Path]:
    """Every folder under `roots` but the skipped ones, telling `onFolder` where it is; stops (with what it has) once
    `cancelled` says so."""
    target = exeName.casefold()
    found = _Found(known)
    for root in roots:
        for folder, subfolders, files in os.walk(root, onerror=lambda _error: None):
            if cancelled():
                return found.paths
            here = Path(folder)
            onFolder(here)
            subfolders[:] = [name for name in subfolders if not _Skipped(here / name)]
            for name in files:
                if name.casefold() == target:
                    found.Add(here / name)
    return found.paths

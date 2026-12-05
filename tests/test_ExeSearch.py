"""The exe search behind + Add automaton, on temp folders: a running automaton first, the shallow look through the
usual places and how deep it goes, the drive walk with its skipped folders, its progress and Cancel, and the exes
the window already lists never offered again."""

from __future__ import annotations

from pathlib import Path

from automaton_manager.desktop import ExeSearch

EXE = "ZZZ-Automaton.exe"


def _Exe(folder: Path, name: str = EXE) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    exe = folder / name
    exe.write_bytes(b"MZ")
    return exe


def test_EveryGameHasItsAutomatonsExe() -> None:
    assert ExeSearch.GAME_EXES == {"Genshin Impact": "Genshin-Automaton.exe", "Honkai: Star Rail": "HSR-Automaton.exe",
                                   "Zenless Zone Zero": "ZZZ-Automaton.exe"}


def test_TheUsualPlacesComeFromTheProfileAndTheEnvironment(tmp_path: Path) -> None:
    environ = {"ProgramFiles": "C:/PF", "ProgramFiles(x86)": "C:/PF86", "APPDATA": "C:/Roaming",
               "LOCALAPPDATA": "C:/Local"}
    folders = ExeSearch.QuickFolders(environ, tmp_path)
    assert [folder for folder, _depth in folders] == [
        tmp_path / "Desktop", tmp_path / "Downloads", tmp_path / "Documents", tmp_path, Path("C:/PF"), Path("C:/PF86"),
        Path("C:/Local/Programs"), Path("C:/Roaming"), Path("C:/Local")]
    assert ExeSearch.QuickFolders({}, tmp_path)[-1] == (tmp_path, 1)


def test_ARunningAutomatonComesFirstThenTheUsualPlacesInOrder(tmp_path: Path) -> None:
    running = _Exe(tmp_path / "running")
    downloads = _Exe(tmp_path / "Downloads" / "ZZZ" / "build")
    desktop = _Exe(tmp_path / "Desktop")
    folders = [(tmp_path / "Desktop", 3), (tmp_path / "Downloads", 3)]
    assert ExeSearch.QuickSearch(EXE, [str(running), str(desktop)], folders, []) == [running, desktop, downloads]


def test_TheQuickSearchStaysShallowAndMatchesTheNameOnly(tmp_path: Path) -> None:
    _Exe(tmp_path / "a" / "b" / "c")
    _Exe(tmp_path / "a", "HSR-Automaton.exe")
    near = _Exe(tmp_path / "a" / "b", "zzz-automaton.EXE")
    assert ExeSearch.QuickSearch(EXE, [], [(tmp_path, 3)], []) == [near]


def test_ListedExesAndSkippedFoldersAreLeftOut(tmp_path: Path) -> None:
    listed = _Exe(tmp_path / "listed")
    _Exe(tmp_path / "node_modules")
    _Exe(tmp_path / ".venv" / "Scripts")
    fresh = _Exe(tmp_path / "fresh")
    assert ExeSearch.QuickSearch(EXE, [], [(tmp_path, 3)], [str(listed)]) == [fresh]
    assert ExeSearch.QuickSearch(EXE, [], [(tmp_path / "missing", 3)], []) == []


def test_TheDriveWalkGoesDeepSaysWhereItIsAndSkipsSystemFolders(tmp_path: Path) -> None:
    deep = _Exe(tmp_path / "Games" / "Tools" / "Automatons" / "ZZZ" / "dist")
    _Exe(tmp_path / "Windows" / "Temp")
    _Exe(tmp_path / "$Recycle.Bin" / "S-1")
    _Exe(tmp_path / "ProgramData" / "Microsoft")
    seen: list[Path] = []
    found = ExeSearch.DeepSearch(EXE, [tmp_path], [], seen.append, lambda: False)
    assert found == [deep]
    assert (tmp_path / "Games" / "Tools") in seen
    assert not [folder for folder in seen if "Windows" in folder.parts]


def test_CancelStopsTheWalk(tmp_path: Path) -> None:
    _Exe(tmp_path / "one")
    _Exe(tmp_path / "two")
    seen: list[Path] = []
    found = ExeSearch.DeepSearch(EXE, [tmp_path], [], seen.append, lambda: len(seen) >= 1)
    assert (found, seen) == ([], [tmp_path])

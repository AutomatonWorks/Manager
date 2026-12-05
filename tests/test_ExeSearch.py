"""The exe search behind + Add automaton, on temp folders and fake indexes: a running automaton first, then each
drive through its index (its recycle bin and System Volume Information left out), a walk of the drives whose index
can't be read with its skipped folders and Cancel, and the exes the window already lists never offered again."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from automaton_manager.desktop import ExeSearch

EXE = "ZZZ-Automaton.exe"


def _Exe(folder: Path, name: str = EXE) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    exe = folder / name
    exe.write_bytes(b"MZ")
    return exe


def _Index(hits: dict[Path, list[Path]]) -> Callable[[Path, str, Callable[[], bool]], list[Path]]:
    """An index search answering from `hits` per drive root; a root missing from it can't be read."""

    def Search(root: Path, _exeName: str, _cancelled: Callable[[], bool]) -> list[Path]:
        if root not in hits:
            raise PermissionError(5, "Access is denied")
        return hits[root]

    return Search


def _Never() -> bool:
    return False


def test_EveryGameHasItsAutomatonsExe() -> None:
    assert ExeSearch.GAME_EXES == {"Genshin Impact": "Genshin-Automaton.exe", "Honkai: Star Rail": "HSR-Automaton.exe",
                                   "Zenless Zone Zero": "ZZZ-Automaton.exe"}


def test_ARunningAutomatonComesFirstThenEachDrivesIndex(tmp_path: Path) -> None:
    running = _Exe(tmp_path / "running")
    onC = _Exe(tmp_path / "c" / "Games")
    onD = _Exe(tmp_path / "d" / "Tools")
    index = _Index({tmp_path / "c": [onC, running], tmp_path / "d": [onD]})
    found = ExeSearch.Search(EXE, [str(running)], [tmp_path / "c", tmp_path / "d"], [], _Never, index)
    assert found == [running, onC, onD]


def test_TheIndexLeavesOutTheRecycleBinAndSystemVolumeInformation(tmp_path: Path) -> None:
    kept = _Exe(tmp_path / "Games")
    recycled = _Exe(tmp_path / "$Recycle.Bin" / "S-1-5-21")
    restorePoint = _Exe(tmp_path / "System Volume Information")
    nested = _Exe(tmp_path / "Games" / "$Recycle.Bin")
    index = _Index({tmp_path: [kept, recycled, restorePoint, nested]})
    assert ExeSearch.Search(EXE, [], [tmp_path], [], _Never, index) == [kept, nested]
    assert ExeSearch.InSkippedDriveFolder(Path("C:/$RECYCLE.BIN/S-1/ZZZ-Automaton.exe"), Path("C:/"))
    assert not ExeSearch.InSkippedDriveFolder(Path("C:/ZZZ-Automaton.exe"), Path("C:/"))


def test_ListedExesAndFilesThatAreGoneAreLeftOut(tmp_path: Path) -> None:
    listed = _Exe(tmp_path / "listed")
    fresh = _Exe(tmp_path / "fresh")
    gone = tmp_path / "gone" / EXE
    index = _Index({tmp_path: [listed, gone, fresh, fresh]})
    assert ExeSearch.Search(EXE, [str(listed)], [tmp_path], [str(listed)], _Never, index) == [fresh]


def test_ADriveWithoutAReadableIndexIsWalkedSkippingSystemFolders(tmp_path: Path) -> None:
    indexed = _Exe(tmp_path / "indexed")
    walked = tmp_path / "walked"
    deep = _Exe(walked / "Games" / "Tools" / "Automatons" / "ZZZ" / "dist", "zzz-automaton.EXE")
    _Exe(walked / "Games", "HSR-Automaton.exe")
    _Exe(walked / "Windows" / "Temp")
    _Exe(walked / "$Recycle.Bin" / "S-1")
    _Exe(walked / "ProgramData" / "Microsoft")
    _Exe(walked / "node_modules")
    _Exe(walked / ".venv" / "Scripts")
    index = _Index({tmp_path / "indexed": [indexed]})
    found = ExeSearch.Search(EXE, [], [walked, tmp_path / "indexed"], [], _Never, index)
    assert found == [deep, indexed]


def test_CancelStopsTheWalkAndTheDrivesAfterIt(tmp_path: Path) -> None:
    _Exe(tmp_path / "one")
    _Exe(tmp_path / "two")
    later = _Exe(tmp_path / "later")
    asked: list[bool] = []

    def Cancelled() -> bool:
        asked.append(True)
        return len(asked) > 2

    # the drive's top folder is walked, then the walk stops before its subfolders and the indexed drive is never read
    index = _Index({tmp_path / "later": [later]})
    assert ExeSearch.Search(EXE, [], [tmp_path, tmp_path / "later"], [], Cancelled, index) == []

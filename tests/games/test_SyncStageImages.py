"""scripts/SyncStageImages.py: the Manager's copy of a game's stage images follows a checkout of its automaton."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "SyncStageImages.py"
_SPEC = importlib.util.spec_from_file_location("SyncStageImages", SCRIPT)
SyncStageImages = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(SyncStageImages)


def _Game(game: str, root: Path, keys: list[str], images: dict[str, bytes]) -> Path:
    package = root / f"{game}_automaton"
    (package / "types").mkdir(parents=True)
    (package / ".img").mkdir()
    entries = "\n".join(f'self._Add(StageEntry(id={index}, type=sType, name="S", image="{key}"))'
                        for index, key in enumerate(keys, 1))
    (package / "types" / "StageDatabase.py").write_text(entries, encoding="utf-8")
    for name, data in images.items():
        (package / ".img" / f"{name}.png").write_bytes(data)
    return root


@pytest.mark.parametrize("name", SyncStageImages.GAMES)
def test_TheCopyHoldsExactlyTheImagesTheStagesName(tmp_path, name):
    game = _Game(name, tmp_path / "game", ["Pic-001", "Pic-002", "Pic-003"],
                 {"Pic-001": b"new", "Pic-002": b"same", "Other-001": b"not a stage"})
    target = tmp_path / "images"
    target.mkdir()
    (target / "Pic-001.png").write_bytes(b"old")
    (target / "Pic-002.png").write_bytes(b"same")
    (target / "Gone-001.png").write_bytes(b"stage removed")

    changed = SyncStageImages.Sync(name, game, target)

    assert changed == ["Gone-001", "Pic-001"]
    assert sorted(path.name for path in target.iterdir()) == ["Pic-001.png", "Pic-002.png"]
    assert (target / "Pic-001.png").read_bytes() == b"new"


def test_ASecondRunChangesNothing(tmp_path):
    game = _Game("zzz", tmp_path / "game", ["Pic-001"], {"Pic-001": b"png"})
    target = tmp_path / "images"

    assert SyncStageImages.Sync("zzz", game, target) == ["Pic-001"]
    assert SyncStageImages.Sync("zzz", game, target) == []

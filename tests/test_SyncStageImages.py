"""scripts/SyncStageImages.py: the Manager's copy of the ZZZ stage images follows a ZZZ-Automaton checkout."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "SyncStageImages.py"
_SPEC = importlib.util.spec_from_file_location("SyncStageImages", SCRIPT)
SyncStageImages = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(SyncStageImages)


def _Game(root: Path, keys: list[str], images: dict[str, bytes]) -> Path:
    (root / "zzz_automaton" / "types").mkdir(parents=True)
    (root / "zzz_automaton" / ".img").mkdir()
    entries = "\n".join(f'self._Add(StageEntry(id={index}, type=sType, name="S", image="{key}"))'
                        for index, key in enumerate(keys, 1))
    (root / "zzz_automaton" / "types" / "StageDatabase.py").write_text(entries, encoding="utf-8")
    for name, data in images.items():
        (root / "zzz_automaton" / ".img" / f"{name}.png").write_bytes(data)
    return root


def test_TheCopyHoldsExactlyTheImagesTheStagesName(tmp_path):
    game = _Game(tmp_path / "game", ["Pic-001", "Pic-002", "Pic-003"],
                 {"Pic-001": b"new", "Pic-002": b"same", "Other-001": b"not a stage"})
    target = tmp_path / "images"
    target.mkdir()
    (target / "Pic-001.png").write_bytes(b"old")
    (target / "Pic-002.png").write_bytes(b"same")
    (target / "Gone-001.png").write_bytes(b"stage removed")

    changed = SyncStageImages.Sync(game, target)

    assert changed == ["Gone-001", "Pic-001"]
    assert sorted(path.name for path in target.iterdir()) == ["Pic-001.png", "Pic-002.png"]
    assert (target / "Pic-001.png").read_bytes() == b"new"


def test_ASecondRunChangesNothing(tmp_path):
    game = _Game(tmp_path / "game", ["Pic-001"], {"Pic-001": b"png"})
    target = tmp_path / "images"

    assert SyncStageImages.Sync(game, target) == ["Pic-001"]
    assert SyncStageImages.Sync(game, target) == []

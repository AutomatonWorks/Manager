"""Brings the Manager's copy of a game's stage images in line with a checkout of its automaton.

The stage modal shows the image a stage's manifest entry names, and the Manager serves it from its own copy so it
shows while the PC is off. The copy holds exactly the images the game's StageDatabase.py names: new or changed ones are
copied, ones no stage names any more are removed. Prints the names it changed, one per line.

    python scripts/SyncStageImages.py <zzz or hsr> <checkout>
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAMES = ("zzz", "hsr")
IMAGE_KEY = re.compile(r'image="([\w-]+)"')


def StageImageKeys(source: str) -> set[str]:
    return set(IMAGE_KEY.findall(source))


def ManagerImages(game: str) -> Path:
    return ROOT / "automaton_manager" / "games" / game / "images"


def Sync(game: str, repo: Path, target: Path) -> list[str]:
    """Copies the named images the game has, removes the ones nothing names; returns the changed names, sorted."""
    package = repo / f"{game}_automaton"
    keys = StageImageKeys((package / "types" / "StageDatabase.py").read_text(encoding="utf-8"))
    target.mkdir(parents=True, exist_ok=True)
    changed = []
    for key in keys:
        source = package / ".img" / f"{key}.png"
        copy = target / f"{key}.png"
        # a stage added before nanoka publishes its sheet has no image yet
        if not source.is_file():
            continue
        if copy.is_file() and (copy.read_bytes() == source.read_bytes()):
            continue
        shutil.copyfile(source, copy)
        changed.append(key)
    for copy in target.glob("*.png"):
        if copy.stem not in keys:
            copy.unlink()
            changed.append(copy.stem)
    return sorted(changed)


def Main() -> int:
    game = sys.argv[1]
    if game not in GAMES:
        sys.exit(f"unknown game {game!r}, use one of {', '.join(GAMES)}")
    for name in Sync(game, Path(sys.argv[2]), ManagerImages(game)):
        print(name)
    return 0


if __name__ == "__main__":
    sys.exit(Main())

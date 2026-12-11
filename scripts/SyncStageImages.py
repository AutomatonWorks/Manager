"""Brings the Manager's copy of the ZZZ stage images in line with a ZZZ-Automaton checkout.

The stage modal shows the image a stage's manifest entry names, and the Manager serves it from its own copy so it
shows while the PC is off. The copy holds exactly the images ZZZ's StageDatabase.py names: new or changed ones are
copied, ones no stage names any more are removed. Prints the names it changed, one per line.

    python scripts/SyncStageImages.py <ZZZ-Automaton checkout>
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANAGER_IMAGES = ROOT / "automaton_manager" / "games" / "zzz" / "images"
STAGE_DATABASE = Path("zzz_automaton") / "types" / "StageDatabase.py"
ZZZ_IMAGES = Path("zzz_automaton") / ".img"
IMAGE_KEY = re.compile(r'image="([\w-]+)"')


def StageImageKeys(source: str) -> set[str]:
    return set(IMAGE_KEY.findall(source))


def Sync(zzzRepo: Path, target: Path) -> list[str]:
    """Copies the named images the game has, removes the ones nothing names; returns the changed names, sorted."""
    keys = StageImageKeys((zzzRepo / STAGE_DATABASE).read_text(encoding="utf-8"))
    target.mkdir(parents=True, exist_ok=True)
    changed = []
    for key in keys:
        source = zzzRepo / ZZZ_IMAGES / f"{key}.png"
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
    for name in Sync(Path(sys.argv[1]), MANAGER_IMAGES):
        print(name)
    return 0


if __name__ == "__main__":
    sys.exit(Main())

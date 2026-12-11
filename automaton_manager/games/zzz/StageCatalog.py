"""The ZZZ stage catalog an automaton's manifest carries (remote_settings "stages"), parsed and checked.

Shape, as commons' RemoteSchema builds it: {"types": [{"id": int, "name": str, "stages": [{"id": int, "name": str,
"image"?: str}]}]},
types and stages in the order the game lists them. A stage's name is its list label, so an Expert Challenge in
burnout mode at manifest time carries the burnout prefix; nothing else marks it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from automaton_manager.games.zzz import StageRules

# ZZZ-Automaton zzz_automaton/types/StageDatabase.py, StageDatabase.BURNOUT
BURNOUT_PREFIX = "[Burnout] "
# an image key names a file in the bundled images folder, so it never carries a path
IMAGE_KEY = re.compile(r"[A-Za-z0-9_-]+")


@dataclass(frozen=True)
class Stage:
    id: int
    name: str
    burnout: bool
    # the stage's image key ("Discs-001"), "" when the manifest names none
    image: str


@dataclass(frozen=True)
class StageType:
    id: int
    name: str
    stages: tuple[Stage, ...]

    def Find(self, stageID: int) -> Stage | None:
        return next((stage for stage in self.stages if (stage.id == stageID)), None)


def Parse(raw: object) -> dict[int, StageType]:
    """Stage types by id, in catalog order. Raises ValueError when the JSON does not have the catalog's shape."""
    if (not isinstance(raw, dict)) or (not isinstance(raw.get("types"), list)):
        raise ValueError("catalog has no types list")  # noqa: TRY004
    types: dict[int, StageType] = {}
    for entry in raw["types"]:
        stageType = _ParseType(entry)
        if stageType.id in types:
            raise ValueError(f"duplicate stage type {stageType.id}")
        types[stageType.id] = stageType
    return types


def Find(types: dict[int, StageType], typeID: int, stageID: int) -> Stage | None:
    stageType = types.get(typeID)
    return None if (stageType is None) else stageType.Find(stageID)


def PresetTypes(types: dict[int, StageType]) -> list[StageType]:
    """The types a preset stage may be picked from."""
    return [stageType for stageType in types.values() if StageRules.PresetAllowed(stageType.id)]


def PlainName(name: str) -> str:
    return name.removeprefix(BURNOUT_PREFIX)


def _ParseType(entry: object) -> StageType:
    if (not isinstance(entry, dict)) or (not isinstance(entry.get("stages"), list)):
        raise ValueError("stage type has no stages list")  # noqa: TRY004
    typeID = _Id(entry)
    stages = tuple(_ParseStage(typeID, stage) for stage in entry["stages"])
    if len({stage.id for stage in stages}) != len(stages):
        raise ValueError(f"duplicate stage id in type {typeID}")
    return StageType(typeID, _Name(entry), stages)


def _ParseStage(typeID: int, entry: object) -> Stage:
    if not isinstance(entry, dict):
        raise ValueError("stage is not an object")  # noqa: TRY004
    name = _Name(entry)
    burnout = (typeID == StageRules.EXPERT_CHALLENGE) and name.startswith(BURNOUT_PREFIX)
    return Stage(_Id(entry), name, burnout, _Image(entry))


def _Id(entry: dict) -> int:
    value = entry.get("id")
    # bool is an int to Python, never an id
    if (not isinstance(value, int)) or isinstance(value, bool) or (value <= 0):
        raise ValueError(f"bad id: {value!r}")
    return value


def _Name(entry: dict) -> str:
    value = entry.get("name")
    if not isinstance(value, str):
        raise ValueError(f"bad name: {value!r}")  # noqa: TRY004
    return value


def _Image(entry: dict) -> str:
    value = entry.get("image", "")
    if (not isinstance(value, str)) or ((value != "") and (not IMAGE_KEY.fullmatch(value))):
        raise ValueError(f"bad image: {value!r}")
    return value

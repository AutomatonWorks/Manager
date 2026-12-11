"""What the stage modal needs about a catalog that the manifest does not say: how each stage type counts its
amount, whether it offers the coffee, and which types a preset stage may be. The rules live in StageRules; the
web never repeats them.
"""

from __future__ import annotations

from automaton_manager.games.zzz import StageCatalog, StageRules


def _DescribeStage(stage: StageCatalog.Stage) -> dict:
    return {"id": stage.id, "name": StageCatalog.PlainName(stage.name), "burnout": stage.burnout, "image": stage.image}


def _DescribeType(stageType: StageCatalog.StageType) -> dict:
    return {
        "id": stageType.id,
        "name": stageType.name,
        "unit": "runs" if StageRules.CountsRuns(stageType.id) else "battery",
        "coffee": StageRules.BonusMode(stageType.id),
        "cardsAdjustable": StageRules.CardsAdjustable(stageType.id),
        "presetAllowed": StageRules.PresetAllowed(stageType.id),
        "stages": [_DescribeStage(stage) for stage in stageType.stages],
    }


def Describe(types: dict[int, StageCatalog.StageType]) -> dict:
    return {"types": [_DescribeType(stageType) for stageType in types.values()]}

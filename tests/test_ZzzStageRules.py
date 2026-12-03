"""ZZZ stage rules the manifest's catalog does not carry."""

import pytest

from automaton_manager.games.zzz import StageRules


@pytest.mark.parametrize(("typeID", "step", "bonusStep", "maxBattery"), [
    (StageRules.AREA_PATROL, 60, 40, 9960),
    (StageRules.BASIC_MATERIAL, 20, 20, 9980),
    (StageRules.EXPERT_CHALLENGE, 40, 20, 9960),
])
def test_Steps(typeID, step, bonusStep, maxBattery):
    assert StageRules.EnergyStep(typeID) == step
    assert StageRules.BonusStep(typeID) == bonusStep
    assert StageRules.MaxBattery(typeID) == maxBattery


@pytest.mark.parametrize(("typeID", "cards", "burnout", "units"), [
    (StageRules.AGENT_SKILL, 3, False, 3),
    (StageRules.AREA_PATROL, 3, False, 1),
    (StageRules.EXPERT_CHALLENGE, 3, False, 1),
    (StageRules.EXPERT_CHALLENGE, 3, True, 2),
])
def test_UnitsPerRun(typeID, cards, burnout, units):
    assert StageRules.UnitsPerRun(typeID, cards, burnout) == units


def test_OnlyNotoriousHuntCountsRuns():
    assert StageRules.CountsRuns(StageRules.NOTORIOUS_HUNT) is True
    assert StageRules.CountsRuns(StageRules.AREA_PATROL) is False


def test_BonusModes():
    assert StageRules.BonusMode(StageRules.NOTORIOUS_HUNT) == StageRules.BONUS_HIDDEN
    assert StageRules.BonusMode(StageRules.AREA_PATROL) == StageRules.BONUS_OFF
    assert StageRules.BonusMode(StageRules.WENGINE_MODIFICATION) == StageRules.BONUS_CHOOSE


def test_PresetAllowed():
    allowed = [typeID for typeID in range(1, 8) if StageRules.PresetAllowed(typeID)]
    assert allowed == [1, 2, 3, 4, 5]

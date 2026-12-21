"""The stage catalog from an automaton's manifest, parsed for the ZZZ stage picker."""

import pytest

from automaton_manager.games.zzz import StageCatalog, StageRules

# invented catalog in the manifest's shape: never the game's real stage list
FAKE_CATALOG = {"types": [
    {"id": StageRules.AREA_PATROL, "name": "Patrol Type", "stages": [
        {"id": 2, "name": "Patrol Two"}, {"id": 1, "name": "[Burnout] Patrol One"}]},
    {"id": StageRules.BASIC_MATERIAL, "name": "Material Type", "stages": [{"id": 1, "name": "Material One"}]},
    {"id": StageRules.NOTORIOUS_HUNT, "name": "Hunt Type", "stages": [{"id": 1, "name": "Hunt One"}]},
    {"id": StageRules.EXPERT_CHALLENGE, "name": "Challenge Type", "stages": [
        {"id": 3, "name": "[Burnout] Challenge Three"}, {"id": 4, "name": "Challenge Four"}]},
]}


def test_ParseKeepsCatalogOrder():
    types = StageCatalog.Parse(FAKE_CATALOG)
    assert list(types) == [1, 2, 6, 7]
    assert [stage.id for stage in types[StageRules.AREA_PATROL].stages] == [2, 1]


def test_OnlyAnExpertChallengeIsBurnout():
    types = StageCatalog.Parse(FAKE_CATALOG)
    assert StageCatalog.Find(types, StageRules.EXPERT_CHALLENGE, 3).burnout is True
    assert StageCatalog.Find(types, StageRules.EXPERT_CHALLENGE, 4).burnout is False
    assert StageCatalog.Find(types, StageRules.AREA_PATROL, 1).burnout is False


def test_FindMissesUnknownIds():
    types = StageCatalog.Parse(FAKE_CATALOG)
    assert StageCatalog.Find(types, StageRules.BASIC_MATERIAL, 9) is None
    assert StageCatalog.Find(types, StageRules.AGENT_SKILL, 1) is None


def test_PresetTypesLeaveOutHuntAndChallenge():
    types = StageCatalog.Parse(FAKE_CATALOG)
    assert [stageType.id for stageType in StageCatalog.PresetTypes(types)] == [1, 2]


def test_PlainNameDropsTheBurnoutPrefix():
    assert StageCatalog.PlainName("[Burnout] Challenge Three") == "Challenge Three"
    assert StageCatalog.PlainName("Challenge Four") == "Challenge Four"


@pytest.mark.parametrize("raw", [
    None,
    {},
    {"types": {}},
    {"types": [{"id": 1, "name": "T"}]},
    {"types": [{"id": 0, "name": "T", "stages": []}]},
    {"types": [{"id": True, "name": "T", "stages": []}]},
    {"types": [{"id": 1, "name": 5, "stages": []}]},
    {"types": [{"id": 1, "name": "T", "stages": ["S"]}]},
    {"types": [{"id": 1, "name": "T", "stages": [{"id": "1", "name": "S"}]}]},
    {"types": [{"id": 1, "name": "T", "stages": [{"id": 1, "name": "S"}, {"id": 1, "name": "R"}]}]},
    {"types": [{"id": 1, "name": "T", "stages": []}, {"id": 1, "name": "U", "stages": []}]},
    {"types": [{"id": 1, "name": "T", "stages": [{"id": 1, "name": "S", "image": 3}]}]},
    {"types": [{"id": 1, "name": "T", "stages": [{"id": 1, "name": "S", "image": "../secret"}]}]},
])
def test_ParseRejectsMalformed(raw):
    with pytest.raises(ValueError):
        StageCatalog.Parse(raw)


def test_AStageKeepsItsImageKeyOrNone():
    types = StageCatalog.Parse({"types": [{"id": 1, "name": "T", "stages": [
        {"id": 1, "name": "Pictured", "image": "Pic-001"}, {"id": 2, "name": "Plain"}]}]})

    assert StageCatalog.Find(types, 1, 1).image == "Pic-001"
    assert StageCatalog.Find(types, 1, 2).image == ""

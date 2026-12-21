import pytest

from automaton_manager.shared import StagePick
from automaton_manager.shared.StagePick import BadPick


def test_AFlatObjectOfWholeNumbersIsAPick():
    pick = {"typeId": 3, "stageId": 12, "amount": 160, "espresso": 0}
    assert StagePick.Check(pick) == pick


@pytest.mark.parametrize("pick", [
    None,
    [],
    {},
    {"typeId": True},
    {"typeId": 1.5},
    {"typeId": "3"},
    {"typeId": 1_000_001},
    {"typeId": -1_000_001},
    {"1typeId": 3},
    {"type id": 3},
    {"a" * 33: 3},
    {f"key{index}": 1 for index in range(9)},
])
def test_ABadPickIsRefused(pick):
    with pytest.raises(BadPick):
        StagePick.Check(pick)


def test_ThePickLimitsAreInclusive():
    assert StagePick.Check({"a": 1_000_000, "b": -1_000_000, "c" + "x" * 31: 0})
    assert StagePick.Check({f"key{index}": 1 for index in range(8)})


def test_TheCommandLineFormIsKeyEqualsNumberJoinedByCommas():
    assert StagePick.ToArgument({"typeId": 3, "stageId": 12, "amount": 160, "espresso": 0}) == \
        "typeId=3,stageId=12,amount=160,espresso=0"
    assert StagePick.ToArgument({"amount": -5}) == "amount=-5"


def test_ThePickIsCheckedAgainBeforeItGoesOnTheCommandLine():
    with pytest.raises(BadPick):
        StagePick.ToArgument({"typeId": "3,stageId=9"})

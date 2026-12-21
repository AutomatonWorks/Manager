"""ZZZ battery math, with expected values worked out from ZZZ-Automaton's StageSelectLogic and StageEnergyCore."""

import pytest

from automaton_manager.games.zzz import Battery, StageRules
from automaton_manager.games.zzz.Battery import BatteryPlan, NotoriousPlan

AP = StageRules.AREA_PATROL
BM = StageRules.BASIC_MATERIAL
EC = StageRules.EXPERT_CHALLENGE


@pytest.mark.parametrize(("typeID", "amount", "expected"), [
    (AP, 40, 60), (AP, 115, 60), (AP, 140, 120), (AP, 350, 300),
    (BM, 9, 20), (BM, 61, 60), (BM, 199, 180),
    (EC, 39, 40), (EC, 110, 80),
    (BM, 9999, 9980),
])
def test_RoundBatteryWithoutDailiesKeepsWholeRuns(typeID, amount, expected):
    assert Battery.RoundBattery(amount, typeID, withDailies=False, espresso=False) == expected


# amount - ((amount + coffee) % bonus step): Area Patrol rounds on 40, everything else on 20
@pytest.mark.parametrize(("typeID", "amount", "espresso", "expected"), [
    (AP, 0, False, 0), (AP, 60, False, 40), (AP, 60, True, 60), (AP, 115, False, 80), (AP, 115, True, 100),
    (BM, 50, False, 40), (BM, 100, True, 100), (BM, 5, True, 0),
])
def test_RoundBatteryWithDailiesLeavesRoomForTheCoffee(typeID, amount, espresso, expected):
    assert Battery.RoundBattery(amount, typeID, withDailies=True, espresso=espresso) == expected


def test_CoffeeTopsUpOnlyWithDailies():
    assert Battery.ApplyCoffeeBattery(40, withDailies=True, espresso=True) == 100
    assert Battery.ApplyCoffeeBattery(40, withDailies=True, espresso=False) == 120
    assert Battery.ApplyCoffeeBattery(40, withDailies=False, espresso=True) == 40


@pytest.mark.parametrize(("typeID", "total", "cards", "burnout", "runs"), [
    (BM, 160, 5, False, [80, 80]),  # one size beats 100,60 at the same run count
    (BM, 260, 5, False, [100, 100, 60]),
    (BM, 120, 5, False, [60, 60]),
    (BM, 140, 4, False, [80, 60]),
    (BM, 60, 1, False, [20, 20, 20]),
    (BM, 0, 5, False, []),
    (AP, 180, 5, False, [60, 60, 60]),
    (EC, 120, 5, False, [40, 40, 40]),
    (EC, 120, 5, True, [80, 40]),
    (EC, 400, 5, True, [80] * 5),
])
def test_SplitBattery(typeID, total, cards, burnout, runs):
    assert Battery.SplitBattery(total, typeID, cards=cards, burnout=burnout) == runs


@pytest.mark.parametrize("cards", [0, 6, -1])
def test_CardsOutsideTheRangeMeanTheCap(cards):
    assert Battery.SplitBattery(100, BM, cards=cards, burnout=False) == [100]


def test_RemotePickWithoutDailiesRoundsASubStepAmountUpToOneRun():
    plan = Battery.PlanRemotePick(BM, 15, withDailies=False, espresso=False, cards=5, burnout=False)
    assert plan == BatteryPlan(20, 20, [20], False)


@pytest.mark.parametrize("amount", [0, 10000])
def test_RemotePickOutOfRangeAmountFallsBackToTheDefault(amount):
    plan = Battery.PlanRemotePick(BM, amount, withDailies=False, espresso=False, cards=5, burnout=False)
    assert plan == BatteryPlan(80, 80, [80], False)


def test_RemotePickWithDailiesAddsTheCoffeeAfterRounding():
    # 50 rounds to 40 so that 40 + 80 is whole runs
    plan = Battery.PlanRemotePick(BM, 50, withDailies=True, espresso=False, cards=5, burnout=False)
    assert plan == BatteryPlan(40, 120, [60, 60], False)


def test_RemotePickEspressoOnACardStage():
    plan = Battery.PlanRemotePick(BM, 100, withDailies=True, espresso=True, cards=5, burnout=False)
    assert plan == BatteryPlan(100, 160, [80, 80], True)


def test_RemotePickAreaPatrolRoundsWithTheSentCoffeeThenDrinksSpecial():
    # rounding sees espresso: 100 - (160 % 40) = 100; the coffee added is Special: 180
    plan = Battery.PlanRemotePick(AP, 100, withDailies=True, espresso=True, cards=5, burnout=False)
    assert plan == BatteryPlan(100, 180, [60, 60, 60], False)


def test_RemotePickAreaPatrolKeepsEspressoWithoutDailies():
    plan = Battery.PlanRemotePick(AP, 100, withDailies=False, espresso=True, cards=5, burnout=False)
    assert plan == BatteryPlan(60, 60, [60], True)


def test_RemotePickBurnoutExpertChallenge():
    plan = Battery.PlanRemotePick(EC, 90, withDailies=True, espresso=False, cards=5, burnout=True)
    assert plan == BatteryPlan(80, 160, [80, 80], False)


@pytest.mark.parametrize(("amount", "plan"), [
    (3, NotoriousPlan(3, 180)),
    (12, NotoriousPlan(9, 540)),
    (0, NotoriousPlan(9, 540)),  # 0 is an invalid battery, so it becomes 80 before the 1-9 clamp
])
def test_NotoriousHuntPlan(amount, plan):
    assert Battery.PlanNotoriousHunt(amount) == plan


def test_PreviewNeverShowsARunTheBatteryCannotPay():
    assert Battery.Preview(BM, 15, withDailies=False, espresso=False, cards=5, burnout=False) == (0, [])


def test_PreviewAtZeroBatteryWithCoffeeIsOneRun():
    assert Battery.Preview(BM, 0, withDailies=True, espresso=True, cards=5, burnout=False) == (60, [60])


def test_PreviewAreaPatrolIsLockedToSpecial():
    # 100 - (180 % 40) + 80
    assert Battery.Preview(AP, 100, withDailies=True, espresso=True, cards=5, burnout=False) == (160, [60, 60])


@pytest.mark.parametrize(("typeID", "withDailies", "espresso", "bonus"), [
    (BM, True, True, 60), (BM, True, False, 80), (BM, False, True, 0),
    (AP, True, True, 80), (StageRules.NOTORIOUS_HUNT, True, True, 0),
])
def test_PreviewBonus(typeID, withDailies, espresso, bonus):
    assert Battery.PreviewBonus(typeID, withDailies=withDailies, espresso=espresso) == bonus


def test_OptimalRunsPicksTheCoffeeThatEvensTheRuns():
    # espresso: 160 -> 80,80; special: 180 -> 100,80 (same runs, wider spread)
    assert Battery.OptimalRuns(BM, 100, withDailies=True, cards=5, burnout=False) == (True, 5)


def test_OptimalRunsPicksTheCardsWithTheEvenestSplit():
    # 140: 5 cards 100,40; 4 cards 80,60; fewer cards take more runs. Without dailies the coffee ties, and a tie
    # keeps the first candidate tried, espresso.
    assert Battery.OptimalRuns(BM, 150, withDailies=False, cards=5, burnout=False) == (True, 4)


def test_OptimalRunsLeavesAFixedTypeOnSpecialAndItsCards():
    assert Battery.OptimalRuns(AP, 100, withDailies=True, cards=3, burnout=False) == (False, 3)

"""ZZZ battery math for a stage pick: rounding, the coffee top-up and the split into runs.

Two views of the same pick:
- PlanRemotePick is what the automaton computes when the Manager sends a pick (ZZZ-Automaton
  zzz_automaton/gui/StageSelectLogic.py, RunRemoteStageSelect then ProcessSelection with preview off), in the same order.
- Preview is what the automaton's own stage picker shows while the amount is typed (automaton_gui
  screens/StagePreview.py over the numbers ZZZ's StageDatabase sends). It never shows a run the battery cannot pay
  for, where the plan rounds a sub-step amount up to one run.

withDailies is the automaton's Lock.CanRunWithDailies(): an interactive auto run (DoDailiesEnergy) whose dailies,
and so today's coffee, are still unclaimed. A plain farm (FarmMats) is False.
"""

from __future__ import annotations

from typing import NamedTuple

from automaton_manager.games.zzz import StageRules


class BatteryPlan(NamedTuple):
    battery: int  # the rounded amount, before the coffee
    spent: int  # battery the runs spend, coffee included
    runs: list[int]  # battery each run spends, largest first
    espresso: bool  # the coffee actually drunk, after Area Patrol's override


class NotoriousPlan(NamedTuple):
    runs: int
    pursuitBattery: int  # battery if every run needs Pursuit of the Depths (no free weekly attempts left)


def ValidateBattery(amount: int) -> int:
    """A remote amount outside 1-9999 falls back to the default (GameIni.ValidateSavedBattery)."""
    if (amount < StageRules.BATTERY_MIN) or (amount > StageRules.BATTERY_MAX):
        return StageRules.BATTERY_DEFAULT
    return amount


def ValidateCards(cards: int) -> int:
    """max_cards_per_run outside 1-5 means the cap (StageDatabase.AdjustableUnits)."""
    return cards if (1 <= cards <= StageRules.CARDS_CAP) else StageRules.CARDS_CAP


def ClampNotoriousRuns(amount: int) -> int:
    return min(StageRules.NOTORIOUS_RUNS_MAX, max(StageRules.NOTORIOUS_RUNS_MIN, amount))


def RoundEnergy(amount: int, typeID: int, bonus: int = 0, roundsUp: bool = True) -> int:
    """With a bonus, floored so amount + bonus lands on the bonus step. Without, whole steps capped at the type's
    max, and a sub-step amount becomes one step (roundsUp) or nothing (StageEnergyCore.RoundEnergy)."""
    if bonus:
        return 0 if (amount == 0) else max(0, amount - ((amount + bonus) % StageRules.BonusStep(typeID)))
    step = StageRules.EnergyStep(typeID)
    if amount < step:
        return step if roundsUp else 0
    return min(StageRules.MaxBattery(typeID), amount - (amount % step))


def RoundBattery(amount: int, typeID: int, *, withDailies: bool, espresso: bool) -> int:
    """StageSelectLogic.RoundBattery: the coffee still to come moves the rounding boundary, so battery + coffee
    is whole runs; at 0 battery the coffee alone is one run."""
    bonus = StageRules.CoffeeBonus(espresso) if withDailies else 0
    return RoundEnergy(amount, typeID, bonus)


def ApplyCoffeeBattery(battery: int, *, withDailies: bool, espresso: bool) -> int:
    """StageSelectLogic.ApplyCoffeeBattery: the coffee claimed with the dailies tops the battery up."""
    return (battery + StageRules.CoffeeBonus(espresso)) if withDailies else battery


def SplitBattery(total: int, typeID: int, *, cards: int, burnout: bool) -> list[int]:
    """Battery each run spends, largest first (StageEnergyCore.SplitEnergy, even split)."""
    step = StageRules.EnergyStep(typeID)
    if total <= 0:
        return []
    units = StageRules.UnitsPerRun(typeID, ValidateCards(cards), burnout)
    return _EvenSplit(total, [count * step for count in range(units, 0, -1)])


def PlanRemotePick(typeID: int, amount: int, *, withDailies: bool, espresso: bool, cards: int,
                   burnout: bool) -> BatteryPlan:
    """What the automaton runs for a battery stage the Manager picked. Notorious Hunt goes to PlanNotoriousHunt."""
    battery = RoundBattery(ValidateBattery(amount), typeID, withDailies=withDailies, espresso=espresso)
    # Area Patrol forces Special, but only after the rounding above used the sent coffee
    if withDailies and (typeID == StageRules.AREA_PATROL):
        espresso = False
    spent = ApplyCoffeeBattery(battery, withDailies=withDailies, espresso=espresso)
    return BatteryPlan(battery, spent, SplitBattery(spent, typeID, cards=cards, burnout=burnout), espresso)


def PlanNotoriousHunt(amount: int) -> NotoriousPlan:
    """The run count the automaton keeps for a remote Notorious Hunt pick; the amount is validated as a battery
    first, like every remote amount."""
    runs = ClampNotoriousRuns(ValidateBattery(amount))
    return NotoriousPlan(runs, runs * StageRules.PURSUIT_OF_THE_DEPTHS_COST)


def PreviewBonus(typeID: int, *, withDailies: bool, espresso: bool) -> int:
    """The coffee the picker's preview adds: none without the checkbox, Special when locked to it."""
    if (not withDailies) or (StageRules.BonusMode(typeID) == StageRules.BONUS_HIDDEN):
        return 0
    if (StageRules.BonusMode(typeID) == StageRules.BONUS_OFF) or (not espresso):
        return StageRules.COFFEE_SPECIAL
    return StageRules.COFFEE_ESPRESSO


def Preview(typeID: int, amount: int, *, withDailies: bool, espresso: bool, cards: int,
            burnout: bool, claimedFirst: bool = False) -> tuple[int, list[int]]:
    """(battery spent, runs) the picker shows for an amount (StagePreview.SpentAndRuns). claimedFirst is the preset
    suite (DoDailiesEnergyPreset): its dailies claim today's coffee before anything is farmed, so the coffee joins
    the amount and the rounding is the plain one (Ultra's preview_for_flow "preset")."""
    if claimedFirst:
        amount += StageRules.CoffeeBonus(espresso)
    bonus = PreviewBonus(typeID, withDailies=withDailies, espresso=espresso)
    if bonus:
        spent = RoundEnergy(amount, typeID, bonus) + bonus
    else:
        spent = RoundEnergy(amount, typeID, roundsUp=False)
    return spent, SplitBattery(spent, typeID, cards=cards, burnout=burnout)


def OptimalRuns(typeID: int, amount: int, *, withDailies: bool, cards: int, burnout: bool,
                claimedFirst: bool = False) -> tuple[bool, int]:
    """The (espresso, cards) needing the fewest runs (StagePreview.OptimalRuns): fewest runs, then the evenest
    split, then the smaller run, then the most battery, then the most cards. A type whose units per run are fixed
    keeps Special and the cards it was given."""
    adjustable = StageRules.CardsAdjustable(typeID)
    coffeeChoices = (True, False) if adjustable else (False,)
    cardChoices = tuple(range(1, StageRules.CARDS_CAP + 1)) if adjustable else (cards,)
    best = None
    for espresso in coffeeChoices:
        for cardCount in cardChoices:
            spent, runs = Preview(typeID, amount, withDailies=withDailies, espresso=espresso, cards=cardCount,
                                  burnout=burnout, claimedFirst=claimedFirst)
            key = _RunsRank(spent, runs, cardCount)
            if (best is None) or (key < best[0]):
                best = (key, espresso, cardCount)
    return best[1], best[2]


def _RunsRank(spent: int, runs: list[int], cards: int) -> tuple:
    if not runs:
        return (1, 0, 0, 0, 0, 0)
    return (0, len(runs), max(runs) - min(runs), max(runs), -spent, -cards)


# Greedy over the run sizes, then one size for every run when that costs no extra run: 160 is 80,80, not 100,60.
def _EvenSplit(value: int, denominations: list[int]) -> list[int]:
    combo: dict[int, int] = {}
    remaining = value
    turns = 0
    for denom in denominations:
        count = remaining // denom
        if count > 0:
            combo[denom] = count
            remaining -= count * denom
            turns += count
    for denom in denominations:
        if (value % denom) == 0:
            count = value // denom
            if count <= turns:
                combo = {denom: count}
                turns = count
    runs: list[int] = []
    for denom, count in combo.items():
        runs.extend([denom] * count)
    return sorted(runs, reverse=True)

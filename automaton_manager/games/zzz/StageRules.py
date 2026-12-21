"""ZZZ stage-type rules the stage picker needs and the manifest's stage catalog does not carry.

Kept in sync by hand with ZZZ-Automaton (zzz_automaton/types/StageTypeDatabase.py, zzz_automaton/types/StageDatabase.py,
zzz_automaton/Constants.py, zzz_automaton/utils/config/GameIni.py): the Manager never imports the automaton.
"""

from __future__ import annotations

# StageType (ZZZ-Automaton zzz_automaton/types/StageTypeDatabase.py)
AREA_PATROL = 1
BASIC_MATERIAL = 2
AGENT_PROMOTION = 3
WENGINE_MODIFICATION = 4
AGENT_SKILL = 5
NOTORIOUS_HUNT = 6
EXPERT_CHALLENGE = 7

# Coffee battery bonus (ZZZ-Automaton zzz_automaton/Constants.py, class Coffee)
COFFEE_ESPRESSO = 60
COFFEE_SPECIAL = 80

# Battery of one Notorious Hunt run with Pursuit of the Depths on (zzz_automaton/Constants.py, PURSUIT_OF_THE_DEPTHS_COST)
PURSUIT_OF_THE_DEPTHS_COST = 60

# Battery a missing or out-of-range remote amount falls back to (zzz_automaton/Constants.py, BatteryDefaults.AMOUNT)
BATTERY_DEFAULT = 80
# Range a remote amount must fall in (zzz_automaton/utils/config/GameIni.py, ValidateSavedBattery)
BATTERY_MIN = 1
BATTERY_MAX = 9999

# Notorious Hunt run count range (zzz_automaton/gui/StageSelectLogic.py ClampNotoriousRuns, StageDatabase.GetEnergyRange)
NOTORIOUS_RUNS_MIN = 1
NOTORIOUS_RUNS_MAX = 9

# Most cards one combat simulation run takes (zzz_automaton/types/StageDatabase.py, UnitsCap)
CARDS_CAP = 5

# Expert Challenge units per run: one charge, two on a burnout stage (StageDatabase.GetMaxUnitsPerRun)
BURNOUT_UNITS_PER_RUN = 2

# The picker's coffee checkbox modes (StageDatabase.BonusMode)
BONUS_CHOOSE = "choose"
BONUS_OFF = "off"
BONUS_HIDDEN = "hidden"


def EnergyStep(typeID: int) -> int:
    """Battery per run (per card on the combat simulations), also the minimum and the plain rounding step."""
    if typeID == AREA_PATROL:
        return 60
    if typeID == EXPERT_CHALLENGE:
        return 40
    return 20


def BonusStep(typeID: int) -> int:
    """What battery + coffee is rounded to."""
    return 40 if (typeID == AREA_PATROL) else 20


def BonusMode(typeID: int) -> str:
    """Hidden for Notorious Hunt, locked to Special for Area Patrol, the user's pick otherwise."""
    if typeID == NOTORIOUS_HUNT:
        return BONUS_HIDDEN
    if typeID == AREA_PATROL:
        return BONUS_OFF
    return BONUS_CHOOSE


def CoffeeBonus(espresso: bool) -> int:
    return COFFEE_ESPRESSO if espresso else COFFEE_SPECIAL


def MaxBattery(typeID: int) -> int:
    """Highest amount the plain rounding keeps: the last whole step under 10000."""
    step = EnergyStep(typeID)
    return (BATTERY_MAX // step) * step


def CountsRuns(typeID: int) -> bool:
    """Notorious Hunt takes a run count, every other type a battery amount."""
    return typeID == NOTORIOUS_HUNT


def CardsAdjustable(typeID: int) -> bool:
    """True when the cards per run are the account's max_cards_per_run rather than fixed by the type."""
    return typeID not in (AREA_PATROL, EXPERT_CHALLENGE, NOTORIOUS_HUNT)


def UnitsPerRun(typeID: int, cards: int, burnout: bool) -> int:
    """Units (cards, discs, charges) one run takes for this pick."""
    if CardsAdjustable(typeID):
        return cards
    if (typeID == EXPERT_CHALLENGE) and burnout:
        return BURNOUT_UNITS_PER_RUN
    return 1


def PresetAllowed(typeID: int) -> bool:
    """The preset launch modes only farm the combat simulations and Area Patrol."""
    return typeID not in (EXPERT_CHALLENGE, NOTORIOUS_HUNT)

"""HSR's Trailblaze Power rules for the preset stage picker, and the preview of what a preset run spends.

Kept in sync by hand with HSR-Automaton (hsr_automaton/types/StageTypeDatabase.py StageType, hsr_automaton/types/StageDatabase.py
GetEnergyStepByType, GetMaxAttemptsByType, GetMaxUnitsPerRun, GetEnergyRange, and commons' StageEnergyCore with
RunSplit "even"): the Manager never imports the automaton.

A preset run spends whatever the game holds, so the amount is the Trailblaze Power HoYoLAB last reported. Like
Ultra's preset preview, an amount below one attempt spends nothing here, where the automaton would round it up
to one attempt it cannot pay for.
"""

from __future__ import annotations

from typing import NamedTuple

# StageType (HSR-Automaton hsr_automaton/types/StageTypeDatabase.py)
ORNAMENT_EXTRACTION = 1
CALYX_GOLD = 2
CALYX_CRIMSON = 3
STAGNANT_SHADOW = 4
CAVERN_OF_CORROSION = 5
ECHO_OF_WAR = 6
TYPES = (ORNAMENT_EXTRACTION, CALYX_GOLD, CALYX_CRIMSON, STAGNANT_SHADOW, CAVERN_OF_CORROSION, ECHO_OF_WAR)

# the account's max_attempts_per_run range (StageDatabase.MaxAttemptsCap)
ATTEMPTS_CAP = 24
AMOUNT_MAX = 9999
# HSR-Automaton hsr_automaton/i18n/Lang_en.py, stage_select.weekly_limit
WEEKLY_LIMIT = "Weekly Limit Reached"


class PowerPreview(NamedTuple):
    spent: int
    attempts: int
    runs: list[int]  # Trailblaze Power each run spends
    immersifiers: int = 0  # attempts they pay for


NOTHING = PowerPreview(0, 0, [])


def Step(typeID: int) -> int:
    """Trailblaze Power one attempt costs."""
    if typeID in (CALYX_GOLD, CALYX_CRIMSON):
        return 10
    if typeID in (STAGNANT_SHADOW, ECHO_OF_WAR):
        return 30
    return 40


def MaxAttempts(typeID: int) -> int:
    """Most attempts one run takes."""
    if typeID in (CALYX_GOLD, CALYX_CRIMSON):
        return 24
    if typeID == STAGNANT_SHADOW:
        return 8
    if typeID == ECHO_OF_WAR:
        return 3
    return 6


def AttemptsPerRun(typeID: int, accountCap: int) -> int:
    """The account's max attempts per run caps every type; one with a lower limit keeps it."""
    return min(MaxAttempts(typeID), accountCap)


def MaxAmount(typeID: int, echoLeft: int | None) -> int:
    """Echo of War tops out at its weekly attempts: the three of the week, or what HoYoLAB says is left of them."""
    step = Step(typeID)
    if typeID == ECHO_OF_WAR:
        attempts = MaxAttempts(typeID) if (echoLeft is None) else min(MaxAttempts(typeID), echoLeft)
        return step * attempts
    return (AMOUNT_MAX // step) * step


def Unavailable(typeID: int, echoLeft: int | None) -> str:
    """Why the type cannot run, "" when it can (StageDatabase.EnergyUnavailableReason)."""
    return WEEKLY_LIMIT if ((typeID == ECHO_OF_WAR) and (echoLeft is not None) and (echoLeft <= 0)) else ""


def Preview(typeID: int, amount: int, accountCap: int, echoLeft: int | None) -> PowerPreview:
    step = Step(typeID)
    spent = 0 if (amount < step) else min(MaxAmount(typeID, echoLeft), amount - (amount % step))
    return PowerPreview(spent, spent // step, _SplitRuns(spent // step, AttemptsPerRun(typeID, accountCap), step))


def PayWithImmersifiers(preview: PowerPreview, count: int, step: int) -> PowerPreview:
    """The game spends an Immersifier on a whole attempt before any power."""
    paid = left = min(count, preview.attempts)
    runs = []
    for power in preview.runs:
        used = min(left, power // step)
        left -= used
        runs.append(power - (used * step))
    return PowerPreview(preview.spent - (paid * step), preview.attempts, runs, paid)


def WeeklyEcho(amount: int, echoLeft: int | None) -> PowerPreview:
    """What the account's Weekly Echo of War takes before the preset stage: every attempt left that the power covers."""
    return Preview(ECHO_OF_WAR, amount, ATTEMPTS_CAP, echoLeft)


def _SplitRuns(attempts: int, perRun: int, step: int) -> list[int]:
    """One size for every run when that costs no extra run, else full runs and the rest."""
    count = -(-attempts // perRun)
    if count and ((attempts % count) == 0):
        return [(attempts // count) * step] * count
    runs = [perRun * step] * (attempts // perRun)
    if attempts % perRun:
        runs.append((attempts % perRun) * step)
    return runs

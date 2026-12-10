"""The picker's preview and its Optimize runs button for each flow (Ultra's games/zzz/battery.py preview_for_flow):
"combat" (the macro farms what the battery holds), "interactive" (the macro claims today's coffee first, unless the
dailies are done) and "preset" (the launch mode claims the coffee with its dailies, then farms everything; the
amount is the battery HoYoLAB last reported, see NotesPrefill).

The math is Battery.py's; this only picks which view of it each flow needs and reads the stage's burnout flag.
"""

from __future__ import annotations

from typing import NamedTuple

from automaton_manager.games.zzz import Battery, StageCatalog, StageRules

FLOWS = ("combat", "interactive", "preset")


class UnknownStage(LookupError):
    pass


class Pick(NamedTuple):
    typeId: int
    stageId: int
    amount: int
    espresso: bool
    cards: int


def _WithDailies(flow: str, dailiesDone: bool) -> bool:
    return (flow == "interactive") and (not dailiesDone)


def _ClaimedFirst(flow: str, dailiesDone: bool) -> bool:
    return (flow == "preset") and (not dailiesDone)


def _Burnout(types: dict[int, StageCatalog.StageType], typeId: int, stageId: int) -> bool:
    stage = StageCatalog.Find(types, typeId, stageId)
    if stage is None:
        raise UnknownStage(f"no stage {typeId}-{stageId} in this automaton's catalog")
    return stage.burnout


def Preview(types: dict[int, StageCatalog.StageType], flow: str, pick: Pick, dailiesDone: bool) -> dict:
    """{"notoriousRuns": n} for Notorious Hunt, else {"batterySpent": n, "runs": [...]}; spent 0 means the battery
    does not pay for one run."""
    burnout = _Burnout(types, pick.typeId, pick.stageId)
    if StageRules.CountsRuns(pick.typeId):
        return {"notoriousRuns": Battery.ClampNotoriousRuns(pick.amount)}
    spent, runs = Battery.Preview(pick.typeId, pick.amount, withDailies=_WithDailies(flow, dailiesDone),
                                  espresso=pick.espresso, cards=pick.cards, burnout=burnout,
                                  claimedFirst=_ClaimedFirst(flow, dailiesDone))
    return {"batterySpent": spent, "runs": runs}


def Optimize(types: dict[int, StageCatalog.StageType], flow: str, pick: Pick, dailiesDone: bool) -> dict:
    """The coffee and card count that need the fewest runs. "applies" is False where there is no lever (Notorious
    Hunt); "cardsApply" says whether the card count is the account's to change for this type."""
    burnout = _Burnout(types, pick.typeId, pick.stageId)
    if StageRules.CountsRuns(pick.typeId):
        return {"applies": False}
    withDailies = _WithDailies(flow, dailiesDone)
    claimedFirst = _ClaimedFirst(flow, dailiesDone)
    espresso, cards = Battery.OptimalRuns(pick.typeId, pick.amount, withDailies=withDailies, cards=pick.cards,
                                          burnout=burnout, claimedFirst=claimedFirst)
    spent, runs = Battery.Preview(pick.typeId, pick.amount, withDailies=withDailies, espresso=espresso, cards=cards,
                                  burnout=burnout, claimedFirst=claimedFirst)
    return {"applies": True, "espresso": espresso, "cards": cards,
            "cardsApply": StageRules.CardsAdjustable(pick.typeId), "batterySpent": spent, "runs": runs}

"""What the source switches and the filter rules make of one item, applied when it is shown and when it would notify.
Precedence: a source switched off (the item is left out entirely) over a HIDE rule over a MUTE rule. None of it
touches the item's done, snooze or reminder state."""

from __future__ import annotations

from collections.abc import Callable

from automaton_manager.eventcalendar.sources import SourceSwitches
from automaton_manager.eventcalendar.timing import CalendarRules

VERDICT_OFF = "off"

# (game, item) -> VERDICT_OFF, CalendarRules.ACTION_HIDE, CalendarRules.ACTION_MUTE or None
type Verdict = Callable[[str, dict], str | None]


def VerdictFor(switches: dict[str, bool], rules: list[dict]) -> Verdict:
    def Judge(game: str, item: dict) -> str | None:
        if not SourceSwitches.OriginIsOn(switches, item.get("origin")):
            return VERDICT_OFF
        return CalendarRules.ActionFor(rules, game, item)

    return Judge


def ShowAll(_game: str, _item: dict) -> str | None:
    return None


def MayNotify(verdict: str | None) -> bool:
    return verdict is None

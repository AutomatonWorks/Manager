"""Escalation detection over note lines (Ultra's api/hoyo/levels.py helpers): a line is known by its label, the text
before the first colon, and escalates when its level climbs the traffic light. The levels themselves are
eventcalendar.Levels', the thresholds alerts.Thresholds'."""

from __future__ import annotations

from automaton_manager.eventcalendar.items.Levels import LEVEL_NORMAL, LEVEL_URGENT, LEVEL_WARN

# DONE, and anything else not ranked, is 0: finishing something is never an escalation
_LEVEL_RANK = {LEVEL_NORMAL: 0, LEVEL_WARN: 1, LEVEL_URGENT: 2}


def LineLabel(text: str) -> str:
    """A line's identity across refreshes ("Resin", "Dailies", ...); the value side changes constantly."""
    return text.split(":", 1)[0]


def LineLevels(lines: list[tuple[str, str]]) -> dict[str, str]:
    """{label: level} of the warn and urgent lines."""
    return {LineLabel(text): level for text, level in lines if _LEVEL_RANK.get(level, 0) > 0}


def LevelRank(level: str) -> int:
    return _LEVEL_RANK.get(level, 0)


def LevelRose(previous: str | None, level: str) -> bool:
    return LevelRank(level) > LevelRank(previous or LEVEL_NORMAL)


def EscalatedLines(previous: dict[str, str], lines: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """The lines whose level rose above the previous snapshot's; a new line counts too."""
    return [(text, level) for text, level in lines if LevelRose(previous.get(LineLabel(text)), level)]

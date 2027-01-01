"""Server-side escalation detection over the note lines (the escalation half of Ultra's manager/poller.py): which
lines turned amber or red, and which milestones were reached, since the last look at each note card.

The previous levels live in memory: a live snapshot of a remote API has no stored object to hang them on. So the first
look at a card after a start records where everything is and says nothing; otherwise a restart would report every
line that is merely still amber as if it had just turned."""

from __future__ import annotations

import logging

from automaton_manager.hoyolab.Milestones import ActiveMilestones
from automaton_manager.hoyolab.NoteLevels import EscalatedLines, LevelRank, LineLabel, LineLevels
from automaton_manager.hoyolab.NoteLines import FormatLines

log = logging.getLogger("automaton_manager.notes")

type Messages = dict[str, str]

# above every level's rank
MILESTONE_RANK = 3


class EscalationWatch:
    def __init__(self) -> None:
        # {cardKey: {line label: level}}
        self._previousLevels: dict[str, dict] = {}
        # {cardKey: {line label}} of the milestones active at the last look
        self._previousMilestones: dict[str, set] = {}

    def Check(self, result: dict, hidden: dict, thresholds: dict) -> dict[str, Messages]:
        """{cardKey: {label: message}} to notify about. Errors and stale notes are skipped; hidden lines are per
        game."""
        out: dict[str, Messages] = {}
        pairs = result.get("pairs", {})
        for key, note in result.get("notes", {}).items():
            if ("error" in note) or note.get("stale"):
                continue
            game, uid = pairs[key]["game"], pairs[key]["uid"]
            # one card's notes changing shape must not silence the others
            try:
                escalated = self._CheckCard(key, game, note["data"], uid, set(hidden.get(game, [])), thresholds)
            except Exception as error:
                log.warning("escalation check failed for %s: %s", key, error)
                continue
            if escalated:
                out[key] = escalated
        return out

    def Standing(self, key: str) -> dict[str, int] | None:
        """{label: rank} of the lines at a level or milestone at the last good look; None before the first one."""
        if (key not in self._previousLevels) or (key not in self._previousMilestones):
            return None
        levels = {label: LevelRank(level) for label, level in self._previousLevels[key].items()}
        return levels | dict.fromkeys(self._previousMilestones[key], MILESTONE_RANK)

    def _CheckCard(self, key: str, game: str, data: dict, uid: str, hiddenLabels: set[str],
                   thresholds: dict) -> Messages:
        # a line hidden on the dashboard must not push either
        lines = [(text, level) for text, level in FormatLines(game, data, uid, thresholds)
                 if LineLabel(text) not in hiddenLabels]
        firstSight = key not in self._previousLevels
        escalated = EscalatedLines(self._previousLevels.get(key, {}), lines)
        self._previousLevels[key] = LineLevels(lines)
        reached = self._ReachedMilestones(key, game, data, uid, hiddenLabels)
        if firstSight:
            return {}
        # The milestone says the same thing as its line, only better.
        messages = {LineLabel(text): text for text, level in escalated}
        messages.update(reached)
        return messages

    def _ReachedMilestones(self, key: str, game: str, data: dict, uid: str, hiddenLabels: set[str]) -> dict[str, str]:
        """{label: message} of the milestones this card reached since the last look."""
        current = {label: message for label, message in ActiveMilestones(game, data, uid).items()
                   if label not in hiddenLabels}
        previous = self._previousMilestones.get(key, set())
        self._previousMilestones[key] = set(current)
        return {label: message for label, message in current.items() if label not in previous}

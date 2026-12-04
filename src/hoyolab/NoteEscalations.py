"""Server-side escalation detection over the note lines (the escalation half of Ultra's manager/poller.py): which
lines turned amber or red, and which milestones were reached, since the last look at each game.

The previous levels live in memory: a live snapshot of a remote API has no stored object to hang them on. So the first
look at a game after a start records where everything is and says nothing; otherwise a restart would report every
line that is merely still amber as if it had just turned."""

from __future__ import annotations

import logging

from automaton_manager.eventcalendar.Levels import LEVEL_URGENT
from automaton_manager.hoyolab.Milestones import ActiveMilestones
from automaton_manager.hoyolab.NoteLevels import EscalatedLines, LineLabel, LineLevels
from automaton_manager.hoyolab.NoteLines import FormatLines

log = logging.getLogger("automaton_manager.notes")

type Lines = list[tuple[str, str]]


class EscalationWatch:
    def __init__(self) -> None:
        # {game: {line label: level}}
        self._previousLevels: dict[str, dict] = {}
        # {game: {line label}} of the milestones active at the last look
        self._previousMilestones: dict[str, set] = {}

    def Check(self, result: dict, hidden: dict, thresholds: dict) -> dict[str, Lines]:
        """{game: [(text, level), ...]} to notify about. Errors and stale notes are skipped."""
        out: dict[str, Lines] = {}
        for game, note in result.get("notes", {}).items():
            if ("error" in note) or note.get("stale"):
                continue
            # one game's notes changing shape must not silence the others
            try:
                escalated = self._CheckGame(game, note["data"], result.get("uids", {}).get(game),
                                            set(hidden.get(game, [])), thresholds)
            except Exception as error:
                log.warning("escalation check failed for %s: %s", game, error)
                continue
            if escalated:
                out[game] = escalated
        return out

    def _CheckGame(self, game: str, data: dict, uid: str | None, hiddenLabels: set[str], thresholds: dict) -> Lines:
        # a line hidden on the dashboard must not push either
        lines = [(text, level) for text, level in FormatLines(game, data, uid, thresholds)
                 if LineLabel(text) not in hiddenLabels]
        firstSight = game not in self._previousLevels
        escalated = EscalatedLines(self._previousLevels.get(game, {}), lines)
        self._previousLevels[game] = LineLevels(lines)
        reached = self._ReachedMilestones(game, data, uid, hiddenLabels)
        if reached:
            # the milestone says the same thing as its line, only better
            escalated = [(text, level) for text, level in escalated if LineLabel(text) not in reached]
            escalated += [(message, LEVEL_URGENT) for message in reached.values()]
        return [] if firstSight else escalated

    def _ReachedMilestones(self, game: str, data: dict, uid: str | None, hiddenLabels: set[str]) -> dict[str, str]:
        """{label: message} of the milestones this game reached since the last look."""
        current = {label: message for label, message in ActiveMilestones(game, data, uid).items()
                   if label not in hiddenLabels}
        previous = self._previousMilestones.get(game, set())
        self._previousMilestones[game] = set(current)
        return {label: message for label, message in current.items() if label not in previous}

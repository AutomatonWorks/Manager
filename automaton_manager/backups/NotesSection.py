"""The "notes" part of a backup: the note lines hidden from the notes pane (Ultra's notes_hidden; Ultra's note
thresholds are the Manager's own "thresholds" section), which note cards show (notesCards) and their order
(notesOrder). A game whose entry is not a list of texts, or a card whose choice is not true/false, is skipped with a
warning; an order that is not a list of texts is dropped with one. A bundle with no notesCards or notesOrder at all
(Ultra's export: Ultra has neither) leaves the manager's own as they are."""

from __future__ import annotations

from automaton_manager.server.ServerContext import ServerContext


def Collect(context: ServerContext) -> dict:
    return {"notesHidden": {game: list(labels) for game, labels in context.config.notesHidden.items()},
            "notesCards": dict(context.config.notesCards),
            "notesOrder": list(context.config.notesOrder)}


def _ValidLabels(labels: object) -> bool:
    return isinstance(labels, list) and all(isinstance(label, str) for label in labels)


def _Cards(section: dict) -> tuple[dict[str, bool], list[str]]:
    submitted = section.get("notesCards") or {}
    if not isinstance(submitted, dict):
        return {}, ["note cards skipped: not an object"]
    cards = {key: shown for key, shown in submitted.items() if isinstance(shown, bool)}
    return cards, [f"note card {key!r} skipped: not true or false" for key in submitted if key not in cards]


def _Order(section: dict) -> tuple[list[str], list[str]]:
    submitted = section.get("notesOrder") or []
    if _ValidLabels(submitted):
        return list(submitted), []
    return [], ["note card order skipped: not a list of card keys"]


def Apply(context: ServerContext, section: dict, dryRun: bool) -> tuple[dict, list[str]]:
    submitted = section.get("notesHidden") or {}
    hidden = {game: list(labels) for game, labels in submitted.items() if _ValidLabels(labels)}
    warnings = [f"hidden note lines of {game!r} skipped: not a list of text lines"
                for game in submitted if game not in hidden]
    cards, cardWarnings = _Cards(section)
    order, orderWarnings = _Order(section)
    if not dryRun:
        context.config.notesHidden = hidden
        if "notesCards" in section:
            context.config.notesCards = cards
        if "notesOrder" in section:
            context.config.notesOrder = order
        context.config.Save(context.dataDir)
    return {"set": len(hidden), "cards": len(cards)}, warnings + cardWarnings + orderWarnings

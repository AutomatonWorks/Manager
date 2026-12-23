"""The "notes" part of a backup: the note lines hidden from the notes pane (Ultra's notes_hidden; Ultra's note
thresholds are the Manager's own "thresholds" section), which note cards show (notesCards), which notify
(notesNotify) and their order (notesOrder). A game whose entry is not a list of texts, or a card whose choice is not
true/false, is skipped with a warning; an order that is not a list of texts is dropped with one. A bundle without one
of the three card settings (Ultra's export has none) leaves the manager's own as it is."""

from __future__ import annotations

from automaton_manager.server.ServerContext import ServerContext


def Collect(context: ServerContext) -> dict:
    return {"notesHidden": {game: list(labels) for game, labels in context.config.notesHidden.items()},
            "notesCards": dict(context.config.notesCards),
            "notesNotify": dict(context.config.notesNotify),
            "notesOrder": list(context.config.notesOrder)}


def _ValidLabels(labels: object) -> bool:
    return isinstance(labels, list) and all(isinstance(label, str) for label in labels)


def _Choices(section: dict, name: str, label: str) -> tuple[dict[str, bool], list[str]]:
    submitted = section.get(name) or {}
    if not isinstance(submitted, dict):
        return {}, [f"{label}s skipped: not an object"]
    choices = {key: choice for key, choice in submitted.items() if isinstance(choice, bool)}
    return choices, [f"{label} {key!r} skipped: not true or false" for key in submitted if key not in choices]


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
    cards, cardWarnings = _Choices(section, "notesCards", "note card")
    notify, notifyWarnings = _Choices(section, "notesNotify", "note card notification")
    order, orderWarnings = _Order(section)
    if not dryRun:
        context.config.notesHidden = hidden
        if "notesCards" in section:
            context.config.notesCards = cards
        if "notesNotify" in section:
            context.config.notesNotify = notify
        if "notesOrder" in section:
            context.config.notesOrder = order
        context.config.Save(context.dataDir)
    return {"set": len(hidden), "cards": len(cards)}, warnings + cardWarnings + notifyWarnings + orderWarnings

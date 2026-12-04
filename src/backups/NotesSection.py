"""The "notes" part of a backup: the note lines hidden from the notes pane (Ultra's notes_hidden; Ultra's note
thresholds are the Manager's own "thresholds" section). A game whose entry is not a list of texts is skipped with a
warning."""

from __future__ import annotations

from automaton_manager.server.ServerContext import ServerContext


def Collect(context: ServerContext) -> dict:
    return {"notesHidden": {game: list(labels) for game, labels in context.config.notesHidden.items()}}


def _ValidLabels(labels: object) -> bool:
    return isinstance(labels, list) and all(isinstance(label, str) for label in labels)


def Apply(context: ServerContext, section: dict, dryRun: bool) -> tuple[dict, list[str]]:
    submitted = section.get("notesHidden") or {}
    hidden = {game: list(labels) for game, labels in submitted.items() if _ValidLabels(labels)}
    warnings = [f"hidden note lines of {game!r} skipped: not a list of text lines"
                for game in submitted if game not in hidden]
    if not dryRun:
        context.config.notesHidden = hidden
        context.config.Save(context.dataDir)
    return {"set": len(hidden)}, warnings

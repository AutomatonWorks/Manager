"""The window's placeholders for Ultra features with no backend in the new system yet: the widget is built exactly as
in Ultra, disabled, and says why, with the same wording as the web dashboard's PendingFeature."""

from __future__ import annotations

PHASE = "phase 6"
SCHEDULES = "Schedules"


def PendingText(what: str) -> str:
    return f"{what} is not ported yet ({PHASE})."


def MarkPending(widget, what: str) -> None:
    widget.setEnabled(False)
    widget.setToolTip(PendingText(what))

"""The run options a row and the settings panel offer (Ultra's FINISH_* and WHEN_DONE_* from config.py and
widgets.py), and the launch-mode dropdown's choices built from an automaton's manifest."""

from __future__ import annotations

UNCHANGED = "- don't change -"

FINISH_ACTIONS = ("minimize", "close", "sleep", "none")
FINISH_LABELS = {"close": "Close the game", "minimize": "Minimize the game", "sleep": "Suspend PC",
                 "none": "Do nothing"}
FINISH_VALUES = {label: value for value, label in FINISH_LABELS.items()}

WHEN_DONE_MODES = ("disable", "sleep", "hibernate", "shutdown")
WHEN_DONE_LABELS = {"disable": "Do nothing", "sleep": "Suspend PC",
                    "hibernate": "Hibernate PC", "shutdown": "Shutdown PC"}
WHEN_DONE_VALUES = {label: value for value, label in WHEN_DONE_LABELS.items()}


def WhenDoneOptions(capabilities: dict[str, bool]) -> list[str]:
    """The power actions this PC supports: many ship with hibernate off or without S3 sleep."""
    return [WHEN_DONE_LABELS[mode] for mode in WHEN_DONE_MODES if capabilities.get(mode, True)]


def ModeOptions(launchModes: list[dict], current: str) -> tuple[list[str], dict[str, str], str]:
    """(option labels, label->value map, selected label) for the launch-mode dropdown, from the automaton's manifest.
    `current` is the stored launch mode ("" = don't change). The desktop only offers launch modes (full
    start-to-finish loops); macros are a web-UI thing, for driving an already-open game without a keyboard."""
    pairs = [(mode["key"], mode["label"]) for mode in launchModes]
    values = [value for value, _label in pairs]
    if current and (current not in values):
        pairs = [*pairs, (current, f"{current} (unknown)")]
    options = [UNCHANGED] + [label for _value, label in pairs]
    labelToValue = {UNCHANGED: ""}
    for value, label in pairs:
        labelToValue[label] = value
    if current:
        selected = next(label for label, value in labelToValue.items() if value == current)
    else:
        selected = UNCHANGED
    return options, labelToValue, selected


def SafeInt(value: str, default: int = 0) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default

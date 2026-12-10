"""The traffic-light thresholds of every game (Ultra's api/hoyo/levels.py), editable in Settings > Alert thresholds.

server.json keeps only the user's overrides; the effective table is these defaults with the overrides on top. A line is
red inside red_h hours of its deadline and amber inside amber_h. "events" is the calendar's line instead: urgent_pct
and warn_pct are percentages of an item's own window, and lead_h is how long before its start it moves onto the card.
The note lines (resin, battery, ...) are kept for the HoYoLAB notes of phase 5. HSR's numbers are a best guess (#5).
"""

from __future__ import annotations

import copy

DEFAULT_THRESHOLDS = {
    "genshin": {
        "events": {"urgent_pct": 15, "warn_pct": 40, "lead_h": 36},
        "resin": {"red_h": 1, "amber_h": 6, "green": True},
        "dailies": {"red_h": 4, "amber_h": 8, "green": False},
        "weekly_boss": {"red_h": 12, "amber_h": 48, "green": True, "target": 3},
        "expedition": {"amber_h": 2, "green": True},
        "realm_coins": {"red_h": 6, "amber_h": 24, "green": True},
        "transformer": {"red_h": 2, "amber_h": 12, "green": True},
        "banner": {"red_h": 24, "amber_h": 72, "green": True},
    },
    "zzz": {
        "events": {"urgent_pct": 15, "warn_pct": 40, "lead_h": 36},
        "battery": {"red_h": 2, "amber_h": 6, "green": True},
        "dailies": {"red_h": 4, "amber_h": 8, "green": False},
        "hollow_zero": {"red_h": 12, "amber_h": 24, "green": True},
        "ridu_weekly": {"red_h": 12, "amber_h": 24, "green": True},
        "banner": {"red_h": 24, "amber_h": 72, "green": True},
    },
    "hsr": {
        "events": {"urgent_pct": 15, "warn_pct": 40, "lead_h": 36},
        "power": {"red_h": 1, "amber_h": 6, "green": True},
        "dailies": {"red_h": 4, "amber_h": 8, "green": False},
        "du_cw": {"red_h": 12, "amber_h": 48, "green": True},
        "echo_of_war": {"red_h": 12, "amber_h": 48, "green": True},
        "banner": {"red_h": 24, "amber_h": 72, "green": True},
    },
}

# {game: [(line, label), ...]}: the rows of the Settings tab, events first
THRESHOLD_FIELDS = {
    "genshin": [
        ("events", "Events & Reminders"), ("resin", "Resin"), ("dailies", "Dailies"),
        ("weekly_boss", "Weekly boss discounts"), ("expedition", "Expeditions"), ("realm_coins", "Realm coins"),
        ("transformer", "Parametric Transformer"), ("banner", "Limited Banner"),
    ],
    "zzz": [
        ("events", "Events & Reminders"), ("battery", "Battery"), ("dailies", "Dailies"),
        ("hollow_zero", "Periodic Conquest"), ("ridu_weekly", "Ridu weekly"), ("banner", "Limited Banner"),
    ],
    "hsr": [
        ("events", "Events & Reminders"), ("power", "Power"), ("dailies", "Dailies"), ("du_cw", "DU/CW"),
        ("echo_of_war", "Echo of War"), ("banner", "Limited Banner"),
    ],
}

# the numeric fields the tab edits, with their allowed range (stored units: hours or percent); target is the weekly
# boss goal, set from Game notes > Lines
FIELD_RANGES = {"red_h": (1, 168), "amber_h": (1, 168), "urgent_pct": (0, 100), "warn_pct": (0, 100),
                "lead_h": (1, 720), "target": (1, 3)}
# counts, never fractional
INTEGER_FIELDS = {"target"}


class BadThresholds(ValueError):
    pass


def Effective(overrides: dict) -> dict:
    """The defaults with the user's overrides on top."""
    table = copy.deepcopy(DEFAULT_THRESHOLDS)
    for game, lines in overrides.items():
        for line, values in lines.items():
            if (game in table) and (line in table[game]):
                table[game][line].update(values)
    return table


def _CheckedValue(where: str, value: object, field: str) -> float:
    low, high = FIELD_RANGES[field]
    if isinstance(value, bool) or (not isinstance(value, int | float)) or (not low <= value <= high):
        raise BadThresholds(f"{where}: must be a number {low}-{high}")
    if field in INTEGER_FIELDS:
        if value != int(value):
            raise BadThresholds(f"{where}: must be a whole number {low}-{high}")
        return int(value)
    return round(float(value), 1)


def _LineOverrides(where: str, values: object, defaults: dict) -> dict:
    """The fields of one submitted line that differ from their defaults."""
    if not isinstance(values, dict):
        raise BadThresholds(f"{where}: not an object")
    changed = {}
    for field, value in values.items():
        if (field not in FIELD_RANGES) and (defaults.get(field) == value):
            # the whole table comes back, green included; only its default is accepted
            continue
        if (field not in defaults) or (field not in FIELD_RANGES):
            raise BadThresholds(f"{where}.{field}: not editable")
        checked = _CheckedValue(f"{where}.{field}", value, field)
        if checked != defaults[field]:
            changed[field] = checked
    return changed


def Overrides(submitted: object) -> dict:
    """What to store from a submitted table: every numeric field of a known line that differs from its default. An
    unknown game, line or field, a changed green, or a value out of range, raises."""
    if not isinstance(submitted, dict):
        raise BadThresholds("thresholds: not an object")
    overrides: dict[str, dict] = {}
    for game, lines in submitted.items():
        if (game not in DEFAULT_THRESHOLDS) or (not isinstance(lines, dict)):
            raise BadThresholds(f"thresholds.{game}: unknown game")
        for line, values in lines.items():
            defaults = DEFAULT_THRESHOLDS[game].get(line)
            if defaults is None:
                raise BadThresholds(f"thresholds.{game}.{line}: unknown line")
            changed = _LineOverrides(f"thresholds.{game}.{line}", values, defaults)
            if changed:
                overrides.setdefault(game, {})[line] = changed
    return overrides

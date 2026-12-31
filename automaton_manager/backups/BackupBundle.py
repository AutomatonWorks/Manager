"""Back up and restore everything the user built by hand in the manager as one JSON bundle (Ultra's backup.py).

Apply always REPLACES each selected section wholesale (see CalendarSection for what that means for calendar items:
the source cache under the user's edits survives). Clearing a section is Apply with EmptyBundle, not its own code.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from automaton_manager import VERSION as MANAGER_VERSION
from automaton_manager.backups import (
    CalendarFiltersSection,
    CalendarSection,
    LinksSection,
    NotesSection,
    ScheduleSection,
    SettingsSections,
)
from automaton_manager.backups.BundleFormat import KIND, SECTIONS, VERSION, NewerVersionWarnings, ValidateBundle
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.server.ServerContext import ServerContext

type Applier = Callable[[ServerContext, dict, bool], tuple[dict, list[str]]]


def _ApplyQueuePresets(context: ServerContext, section: dict, dryRun: bool) -> tuple[dict, list[str]]:
    clients = section["clients"]
    known = {client["clientId"] for client in context.registry.List()}
    warnings = [f"Queue presets for unknown PC {key!r} will be kept." for key in clients if key not in known]
    if not dryRun:
        context.dashboard.RestorePresets(clients)
    return {"set": sum(len(presets) for presets in clients.values())}, warnings


_COLLECTORS: dict[str, Callable[[ServerContext], dict]] = {
    "calendar": CalendarSection.Collect,
    "calendarFilters": lambda context: CalendarFiltersSection.Collect(context.calendar),
    "links": LinksSection.Collect,
    "thresholds": SettingsSections.CollectThresholds,
    "games": SettingsSections.CollectGames,
    "notes": NotesSection.Collect,
    "prefs": SettingsSections.CollectPrefs,
    "schedules": ScheduleSection.Collect,
    "queuePresets": lambda context: {"clients": context.dashboard.QueuePresets()},
}

_APPLIERS: dict[str, Applier] = {
    "calendar": CalendarSection.Apply,
    "calendarFilters": lambda context, section, dryRun: CalendarFiltersSection.Apply(context.calendar, section,
                                                                                 dryRun),
    "links": LinksSection.Apply,
    "thresholds": SettingsSections.ApplyThresholds,
    "games": SettingsSections.ApplyGames,
    "notes": NotesSection.Apply,
    "prefs": SettingsSections.ApplyPrefs,
    "schedules": ScheduleSection.Apply,
    "queuePresets": _ApplyQueuePresets,
}


def Collect(context: ServerContext, sections: list[str] | tuple[str, ...] = SECTIONS) -> dict:
    return {"kind": KIND, "version": VERSION, "exportedAt": time.time(), "managerVersion": MANAGER_VERSION,
            "sections": {name: _COLLECTORS[name](context) for name in SECTIONS if name in sections}}


def EmptyBundle() -> dict:
    """What every section holds on a fresh install."""
    defaults = ServerConfig()
    return {"kind": KIND, "version": VERSION, "sections": {
        "calendar": {"items": [], "calendarAccounts": {}, "calendarTracking": "", "calendarAccountOrder": {}},
        "calendarFilters": {"sources": {}, "rules": [], "links": {}},
        "links": {"customLinks": [], "linkIconSize": defaults.linkIconSize,
                  "noteLinkIconSize": defaults.noteLinkIconSize, "linkIconRestyle": defaults.linkIconRestyle},
        "thresholds": {"thresholds": {}},
        "games": {"games": {game: {field: entry[field] for field in SettingsSections.GAME_FIELDS}
                            for game, entry in Games.DefaultGameSettings().items()}},
        "notes": {"notesHidden": {}, "notesCards": {}, "notesNotify": {}, "notesOrder": []},
        "prefs": {"calendarPollHours": defaults.calendarPollHours,
                  "managerPollInterval": defaults.managerPollInterval, "launchTimeout": defaults.launchTimeout,
                  "stallTimeout": defaults.stallTimeout},
        "schedules": {"schedules": []},
        "queuePresets": {"clients": {}},
    }}


def Apply(context: ServerContext, bundle: object, sections: list[str], dryRun: bool = False) -> dict:
    """{counts: {section: {...}}, warnings: [text]}. A malformed bundle raises BadBundle before anything is
    written."""
    bundleSections = ValidateBundle(bundle, sections)
    counts: dict[str, dict] = {}
    warnings = NewerVersionWarnings(bundle)
    for name in SECTIONS:
        # Older bundles predate presets. Only an explicit empty section should clear them.
        if (name == "queuePresets") and (bundleSections.get(name) is None):
            continue
        if name in sections:
            counts[name], sectionWarnings = _APPLIERS[name](context, bundleSections.get(name) or {}, dryRun)
            warnings += sectionWarnings
    return {"counts": counts, "warnings": warnings}

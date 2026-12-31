"""The backup bundle's outer shape: what kind of file it is, its version, the sections it may hold, and the checks a
bundle (untrusted input) passes before any section is written. Each section checks its own rows when it applies them.

Version 1 is Ultra's own bundle (snake_case); the Manager reads version 2 only. Ultra's "Export for Automaton Manager"
writes version 2, so its file restores like any other backup.
"""

from __future__ import annotations

from automaton_manager.server.DashboardState import CheckQueuePresets

KIND = "automaton-manager-backup"
VERSION = 2
ULTRA_VERSION = 1

# in the order a restore applies them
SECTIONS = ("calendar", "calendarFilters", "links", "thresholds", "games", "notes", "prefs", "schedules", "queuePresets")

# the field each section keeps its rows in, and the JSON type it must have
_SECTION_FIELDS = {"calendar": ("items", list), "calendarFilters": ("rules", list), "links": ("customLinks", list), "thresholds": ("thresholds", dict),
                   "games": ("games", dict), "notes": ("notesHidden", dict), "schedules": ("schedules", list)}


class BadBundle(ValueError):
    pass


def IsNumber(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def IsInt(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def CheckSections(sections: list[str]) -> list[str]:
    unknown = [section for section in sections if section not in SECTIONS]
    if unknown:
        raise BadBundle(f"unknown backup section(s): {', '.join(unknown)}")
    return sections


def _CheckVersion(bundle: dict) -> None:
    version = bundle.get("version", VERSION)
    if not IsInt(version):
        raise BadBundle("backup version must be an integer")
    if version == ULTRA_VERSION:
        raise BadBundle("this is a backup from the old Ultra manager (version 1); in Ultra, use Settings > General > "
                        "Export for Automaton Manager and restore that file here")
    if version < ULTRA_VERSION:
        raise BadBundle(f"backup version {version} is not one this manager knows")


def _CheckQueuePresets(section: dict) -> None:
    clients = section.get("clients")
    if not isinstance(clients, dict):
        raise BadBundle("backup section 'queuePresets': clients must be an object")
    for clientId, presets in clients.items():
        if not isinstance(clientId, str) or not clientId:
            raise BadBundle("missing client ID in queue presets")
        try:
            CheckQueuePresets(presets)
        except (ValueError, TypeError) as error:
            raise BadBundle(str(error)) from error


def ValidateBundle(bundle: object, wanted: list[str]) -> dict:
    """The bundle's sections, once its shape is one Apply relies on; a malformed bundle raises BadBundle before
    anything is written (preview included)."""
    if (not isinstance(bundle, dict)) or (bundle.get("kind") != KIND):
        raise BadBundle("not an Automaton Manager backup bundle")
    _CheckVersion(bundle)
    sections = bundle.get("sections")
    if sections is None:
        return {}
    if not isinstance(sections, dict):
        raise BadBundle("backup sections must be an object")
    for name in wanted:
        section = sections.get(name)
        if section is None:
            continue
        if not isinstance(section, dict):
            raise BadBundle(f"backup section {name!r} must be an object")
        if name == "queuePresets":
            _CheckQueuePresets(section)
        rowsField = _SECTION_FIELDS.get(name)
        if rowsField is None:
            continue
        field, kind = rowsField
        if (section.get(field) is not None) and not isinstance(section[field], kind):
            raise BadBundle(f"backup section {name!r}: {field} must be {'a list' if (kind is list) else 'an object'}")
    return sections


def NewerVersionWarnings(bundle: dict) -> list[str]:
    version = bundle.get("version", VERSION)
    if version > VERSION:
        return [(f"bundle version {version} is newer than this manager supports ({VERSION}); some fields may be "
                 f"ignored")]
    return []

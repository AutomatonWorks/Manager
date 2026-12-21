"""Which calendar sources feed the calendar: one switch per source for every game, kept in server.json under
"calendarSources". A source switched off is not fetched for any game, and its items are hidden everywhere and never
notify; they stay in the store, so switching it back on shows them again at once.

Each source's last fetch outcome lives in the calendar store, per game (CalendarStore.GameEntry's source_status).
"""

from __future__ import annotations

from automaton_manager.eventcalendar.items.ItemShape import ORIGIN_AUTOMATONWORKS, ORIGIN_ENNEAD

SOURCE_ENNEAD = "ennead"
SOURCE_AUTOMATONWORKS = "automatonworks"
SOURCE_NAMES = (SOURCE_ENNEAD, SOURCE_AUTOMATONWORKS)
SOURCE_OF_ORIGIN = {ORIGIN_ENNEAD: SOURCE_ENNEAD, ORIGIN_AUTOMATONWORKS: SOURCE_AUTOMATONWORKS}
ORIGIN_OF_SOURCE = {source: origin for origin, source in SOURCE_OF_ORIGIN.items()}


class BadSource(ValueError):
    pass


def DefaultSources() -> dict[str, bool]:
    return dict.fromkeys(SOURCE_NAMES, True)


def NormalizeSources(raw: object) -> dict[str, bool]:
    """The "calendarSources" object of server.json with a missing switch on. A wrong shape raises, so a bad file is
    reported instead of being replaced by the defaults."""
    if not isinstance(raw, dict):
        raise BadSource("calendarSources: not an object")
    for source, enabled in raw.items():
        if source not in SOURCE_NAMES:
            raise BadSource(f"calendarSources: unknown source {source!r}")
        if not isinstance(enabled, bool):
            raise BadSource(f"calendarSources.{source}: not a boolean")
    return {**DefaultSources(), **raw}


def IsOn(switches: dict[str, bool], source: str) -> bool:
    return switches.get(source, True)


def OriginIsOn(switches: dict[str, bool], origin: str | None) -> bool:
    """A user item has no source to switch off."""
    source = SOURCE_OF_ORIGIN.get(origin or "")
    return (source is None) or IsOn(switches, source)


def SetSource(switches: dict[str, bool], source: str, enabled: bool) -> None:
    if source not in SOURCE_NAMES:
        raise BadSource(f"unknown source {source!r}")
    switches[source] = enabled

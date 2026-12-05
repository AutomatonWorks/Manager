"""Which calendar source feeds which game: one switch per source per game, kept in server.json beside the game's
enabled flag (games.<game>.sources). A source switched off is not fetched for that game, and its items there are
hidden and never notify; they stay in the store, so switching it back on shows them again at once.

Each source's last fetch outcome lives in the calendar store (CalendarStore.GameEntry's source_status).
"""

from __future__ import annotations

from automaton_manager.eventcalendar.ItemShape import ORIGIN_AUTOMATONWORKS, ORIGIN_ENNEAD

SOURCE_ENNEAD = "ennead"
SOURCE_AUTOMATONWORKS = "automatonworks"
SOURCE_NAMES = (SOURCE_ENNEAD, SOURCE_AUTOMATONWORKS)
SOURCE_OF_ORIGIN = {ORIGIN_ENNEAD: SOURCE_ENNEAD, ORIGIN_AUTOMATONWORKS: SOURCE_AUTOMATONWORKS}
ORIGIN_OF_SOURCE = {source: origin for origin, source in SOURCE_OF_ORIGIN.items()}


class BadSource(ValueError):
    pass


def DefaultSources() -> dict[str, bool]:
    return dict.fromkeys(SOURCE_NAMES, True)


def CheckSources(game: str, sources: object) -> None:
    if not isinstance(sources, dict):
        raise BadSource(f"games.{game}.sources: not an object")
    for source, enabled in sources.items():
        if source not in SOURCE_NAMES:
            raise BadSource(f"games.{game}.sources: unknown source {source!r}")
        if not isinstance(enabled, bool):
            raise BadSource(f"games.{game}.sources.{source}: not a boolean")


def IsOn(settings: dict[str, dict], game: str, source: str) -> bool:
    return settings[game].get("sources", {}).get(source, True)


def OriginIsOn(settings: dict[str, dict], game: str, origin: str | None) -> bool:
    """A user item has no source to switch off."""
    source = SOURCE_OF_ORIGIN.get(origin or "")
    return (source is None) or IsOn(settings, game, source)


def SetSource(settings: dict[str, dict], game: str, source: str, enabled: bool) -> None:
    if source not in SOURCE_NAMES:
        raise BadSource(f"unknown source {source!r}")
    settings[game].setdefault("sources", DefaultSources())[source] = enabled

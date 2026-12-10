"""The network side of the calendar's sources: one call returns one game's raw JSON. The calendar takes these as
CalendarSources, so tests hand in fakes and never reach the network."""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from automaton_manager.eventcalendar.sources import AutomatonWorksApi
from automaton_manager.eventcalendar.sources.Ennead import ENNEAD_URLS

TIMEOUT_SECONDS = 15
USER_AGENT = "AutomatonManager"


def FetchJson(url: str) -> object:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


@dataclass
class CalendarSources:
    # game -> Ennead's raw calendar payload
    fetchEnnead: Callable[[str], object]
    # game -> the AutomatonWorks API document
    fetchAutomatonWorks: Callable[[str], object]


def NetworkSources() -> CalendarSources:
    return CalendarSources(fetchEnnead=lambda game: FetchJson(ENNEAD_URLS[game]),
                           fetchAutomatonWorks=lambda game: FetchJson(AutomatonWorksApi.UrlFor(game)))

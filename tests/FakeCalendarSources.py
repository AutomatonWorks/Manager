"""Invented calendar source data for the tests: an Ennead payload, an AutomatonWorks API document and sources that
hand them out while counting calls. Nothing here comes from a real feed."""

from __future__ import annotations

from automaton_manager.eventcalendar.sources.SourceFetch import CalendarSources

DAY = 86400
HOUR = 3600
# 2026-11-16 12:00 UTC, a Monday
NOW = 1_794_830_400


def EnneadPayload(now: float = NOW, events=None, challenges=None, banners=None) -> dict:
    return {
        "events": events if (events is not None) else [
            {"id": 101, "name": "Test Festival", "type_name": "ActivityTypeOther",
             "start_time": int(now - DAY), "end_time": int(now + (10 * DAY))},
        ],
        "challenges": challenges if (challenges is not None) else [
            # 04:00 on the Asia server, where the challenges reset
            {"id": 7, "name": "Trial Tower", "type_name": "ChallengeTypeChasm",
             "start_time": int(now - (5 * DAY) + (8 * HOUR)), "end_time": int(now + (37 * DAY) + (8 * HOUR))},
        ],
        "banners": banners or [],
    }


def AwDocument(game: str = "zzz", now: float = NOW, **lists) -> dict:
    document = {
        "schema": 2, "game": game, "version": "9.9", "revision": 1, "name": "Invented Patch",
        "patch": {"start": int(now - (2 * DAY)), "end": int(now + (40 * DAY)), "days": 42, "maintenance_hours": 5,
                  "predownload": {"start": int(now - (4 * DAY)), "end": int(now - (2 * DAY))}},
        "upcoming": None,
        "events": [{"id": "test-festival", "title": "Test Festival", "start": {"utc": int(now - DAY)},
                    "end": {"utc": int(now + (10 * DAY))}, "post_id": "1"}],
        "banners": [], "store": [], "battlepass": [],
        "bounties": [{"id": "DataBounty", "title": "Data Bounty", "multiplier": 2,
                      "start": {"server": "2026-11-20T04:00"}, "end": {"server": "2026-11-25T03:59"},
                      "post_id": "2"}],
        "new_stages": [], "burnout": [], "updated_at": "2026-11-15T00:00:00+00:00",
    }
    document.update(lists)
    return document


class FakeSources:
    """Sources that return whatever the test put in, or raise what it put in, and count the calls."""

    def __init__(self, ennead=None, automatonWorks=None) -> None:
        self.ennead = ennead if (ennead is not None) else {}
        self.automatonWorks = automatonWorks if (automatonWorks is not None) else {}
        self.calls: list[tuple[str, str]] = []
        self.onFetch = None

    def _Fetch(self, source: str, answers: dict, game: str) -> object:
        self.calls.append((source, game))
        if self.onFetch:
            self.onFetch()
        answer = answers.get(game, OSError(f"no fake {source} data for {game}"))
        if isinstance(answer, Exception):
            raise answer
        return answer

    def Sources(self) -> CalendarSources:
        return CalendarSources(fetchEnnead=lambda game: self._Fetch("ennead", self.ennead, game),
                               fetchAutomatonWorks=lambda game: self._Fetch("aw", self.automatonWorks, game))

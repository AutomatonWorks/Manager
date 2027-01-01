"""The banner cards: what runs now and who comes next, from both sources' phases."""

import pytest
from FakeCalendarSources import DAY, HOUR, NOW, AwDocument, EnneadPayload, FakeSources

from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.sources import AutomatonWorksApi, Games
from automaton_manager.eventcalendar.sources.SourceSwitches import SOURCE_AUTOMATONWORKS

ASIA = 8 * HOUR


@pytest.fixture(name="fakes")
def FakesFixture():
    return FakeSources()


@pytest.fixture(name="service")
def ServiceFixture(tmp_path, fakes):
    return CalendarService(tmp_path, Games.DefaultGameSettings(), lambda: None, fakes.Sources(), clock=lambda: NOW)


def _Wish(name, start, end, five=(), four=(), weapons=()):
    return {"name": name, "version": "5.0", "start_time": start, "end_time": end,
            "characters": [{"name": n, "rarity": 5} for n in five] + [{"name": n, "rarity": 4} for n in four],
            "weapons": [{"name": n, "rarity": 5} for n in weapons]}


def _ApiPhase(start, end, five=(), weapons=(), name=None):
    return {"version": "9.9", "name": name, "start": start, "end": end,
            "characters": {"five": list(five), "four": []}, "weapons": {"five": list(weapons), "four": []}}


def _Card(service, game="zzz", now=None):
    return service.Payload(now)["banners"][game]


def _ZzzBanner(kind, start, end, name):
    items = {"agents" if (kind == "CHARACTER") else "w_engines": [{"name": name, "rarity": "S"}]}
    return {"banner_type": f"GACHA_TYPE_{kind}_UP", "version": "9.9~10.0", "start_time": start, "end_time": end, **items}


def test_BannersRunningTogetherShareOneCard(service, fakes):
    now = NOW + ASIA - (1 * HOUR)
    fakes.ennead["genshin"] = EnneadPayload(banners=[
        _Wish("Character Event Wish", now - (9 * DAY), now + (5 * DAY), ["A"], ["B"]),
        _Wish("Character Event Wish-2", now - (8 * DAY), now + (9 * DAY), ["C"], ["B"]),
        _Wish("Weapon Event Wish", now - (9 * DAY), now + (5 * DAY), weapons=["W"]),
        _Wish("Chronicled Wish", now - (9 * DAY), now + (6 * DAY), ["Old"])])
    service.Refresh()
    card = _Card(service, "genshin")
    assert (card["characters"], card["weapons"]["five"]) == ({"five": ["C", "A"], "four": ["B"]}, ["W"])
    assert (card["special"]["name"], card["special"]["characters"]) == ("Chronicled Wish", ["Old"])
    assert [span["name"] for span in card["calendar"]] == ["Limited banner", "Chronicled Wish"]
    assert card["calendar"][0]["end_time"] == card["end_time"]
    assert card["next"] is None


def test_TheNextPhaseTakesOverWhenItStartsWithoutAnotherFetch(service, fakes):
    fakes.ennead["zzz"] = EnneadPayload(banners=[
        _ZzzBanner("CHARACTER", NOW - (9 * DAY), NOW + (5 * DAY), "Now"),
        _ZzzBanner("CHARACTER", NOW + (20 * DAY), NOW + (30 * DAY), "Later"),
        _ZzzBanner("CHARACTER", NOW + (6 * DAY), NOW + (15 * DAY), "Soon"),
        _ZzzBanner("WEAPON", NOW + (6 * DAY), NOW + (15 * DAY), "Engine")])
    service.Refresh()
    card = _Card(service)
    assert card["characters"]["five"] == ["Now"]
    assert (card["next"]["characters"]["five"], card["next"]["weapons"]["five"]) == (["Soon"], ["Engine"])
    later = _Card(service, now=NOW + (8 * DAY))
    assert (later["characters"]["five"], later["next"]["characters"]["five"]) == (["Soon"], ["Later"])


def test_TheApiNamesWinAndEnneadFillsWhatItLacks(service, fakes):
    fakes.ennead["zzz"] = EnneadPayload(banners=[
        _ZzzBanner("WEAPON", NOW - (9 * DAY), NOW + (5 * DAY), "Misnamed"),
        _ZzzBanner("CHARACTER", NOW + (9 * DAY), NOW + (15 * DAY), "Announced")])
    fakes.automatonWorks["zzz"] = AwDocument(banner_phases=[
        _ApiPhase({"utc": NOW - DAY}, {"utc": NOW + DAY}, weapons=["Official"])])
    service.Refresh()
    card = _Card(service)
    assert (card["weapons"]["five"], card["next"]["characters"]["five"]) == (["Official"], ["Announced"])
    service.SetSource(SOURCE_AUTOMATONWORKS, False)
    assert _Card(service)["weapons"]["five"] == ["Misnamed"]


def test_WhoComesShowsWithoutDatesAndWithNothingRunning(service, fakes):
    fakes.automatonWorks["zzz"] = AwDocument(banner_phases=[_ApiPhase(None, None, ["Undated"])])
    service.Refresh()
    card = _Card(service)
    assert card["next"] == {"version": "9.9", "start_time": None, "characters": {"five": ["Undated"], "four": []},
                            "weapons": {"five": []}}
    assert (card["characters"]["five"], card["end_time"]) == ([], None)


def test_ServerTimesFollowTheRegion(service, fakes):
    fakes.automatonWorks["zzz"] = AwDocument(banner_phases=[
        _ApiPhase({"server": "2026-11-20T12:00"}, {"server": "2026-11-30T12:00"}, ["Soon"])])
    service.Refresh()
    before = _Card(service)["next"]["start_time"]
    service.SetRegion("zzz", "asia")
    assert _Card(service)["next"]["start_time"] == before - (7 * HOUR)


def test_AStoreFromBeforeThePhasesFetchesThemAtOnce(service, fakes):
    fakes.automatonWorks["zzz"] = AwDocument(banner_phases=[_ApiPhase(None, None, ["Undated"])])
    service.Refresh()

    def _Age(data):
        del data["games"]["zzz"]["aw_banner_phases"]

    service.Edit(_Age)
    service.Refresh()
    assert _Card(service)["next"]["characters"]["five"] == ["Undated"]


def test_MalformedPhasesAreRefused():
    with pytest.raises(AutomatonWorksApi.UnsupportedDocument):
        AutomatonWorksApi.ParsePhases(AwDocument(banner_phases=[{"version": "9.9"}]), 1)

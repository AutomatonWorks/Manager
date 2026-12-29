"""Settings > Sources > Clear through the route: one game's source items go and come back from a fresh fetch, the
user's items, the other games and the filter rules stay. The sources are fakes; nothing reaches the network."""

import time

import pytest
from conftest import LogIn, OfflineIcons
from FakeCalendarSources import DAY, HOUR, AwDocument, EnneadPayload, FakeSources
from fastapi.testclient import TestClient

from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig

FESTIVAL = "zzz:events:101:Test Festival"
AW_FESTIVAL = "zzz:aw:events:test-festival"
BOUNTY = "zzz:aw:bounties:DataBounty"
STALE_STORE_ITEM = "zzz:aw:store:invented-supply"
HSR_FESTIVAL = "hsr:events:101:Test Festival"
USER_KEY = "zzz:file:manual:UserChore"


@pytest.fixture(name="fakes")
def FakesFixture():
    now = time.time()
    return FakeSources(ennead={"zzz": EnneadPayload(now), "hsr": EnneadPayload(now)},
                       automatonWorks={"zzz": AwDocument(now=now)})


@pytest.fixture(name="api")
def ApiFixture(tmp_path, fakes):
    app = CreateApp(ServerConfig(agentToken="test-token", backupAuto=False), tmp_path / "data",
                    webDir=tmp_path / "no-web", calendarSources=fakes.Sources(), iconFetcher=OfflineIcons)
    with TestClient(app) as testClient:
        LogIn(testClient)
        testClient.post("/api/calendar/refresh")
        yield testClient


def _Store(api):
    return api.app.state.context.calendar.store


def _Keys(api, game="zzz"):
    with _Store(api).Transaction() as (data, _mark):
        return set(data["games"][game]["items"])


def _PlantStaleItem(api):
    """An item the API no longer lists, as an older parser left it, with the user's done on it."""
    now = int(time.time())
    with _Store(api).Transaction() as (data, mark):
        data["games"]["zzz"]["items"][STALE_STORE_ITEM] = {
            "key": STALE_STORE_ITEM, "game": "zzz", "origin": "automatonworks", "category": "event",
            "name": "Invented Supply", "start_time": now - DAY, "end_time": now + DAY,
            "accounts": {"0": {"done": True}}}
        mark()


def _AddUserItem(api):
    now = int(time.time())
    api.post("/api/calendar/items", json={"game": "zzz", "key": USER_KEY, "category": "event",
                                          "name": "Invented chore", "startTime": now - HOUR, "endTime": now + DAY})


def test_ClearingAGameRebuildsItsSourceItemsAndKeepsTheUsersAndOtherGames(api, fakes):
    _PlantStaleItem(api)
    _AddUserItem(api)
    hsrBefore = _Keys(api, "hsr")
    sourceItems = _Keys(api) - {USER_KEY}
    fakes.calls.clear()
    reply = api.post("/api/calendar/sources/clear", json={"game": "zzz"}).json()
    assert reply["removed"] == len(sourceItems)
    assert "ennead" in reply["sources"]
    keys = _Keys(api)
    assert {FESTIVAL, AW_FESTIVAL, BOUNTY, USER_KEY} <= keys
    assert STALE_STORE_ITEM not in keys
    assert {("ennead", "zzz"), ("aw", "zzz")} <= set(fakes.calls)
    assert ("ennead", "hsr") not in fakes.calls
    assert _Keys(api, "hsr") == hsrBefore


def test_ClearingDropsTheStateAndLinksOnTheOldItems(api):
    assert api.post("/api/calendar/links", json={"key": FESTIVAL, "otherKey": BOUNTY}).json() == {"linked": True}
    with _Store(api).Transaction() as (data, mark):
        assert data["games"]["zzz"]["links"] != {}
        data["games"]["zzz"]["items"][FESTIVAL]["accounts"] = {"0": {"done": True}}
        mark()
    assert api.post("/api/calendar/sources/clear", json={"game": "zzz"}).status_code == 200
    with _Store(api).Transaction() as (data, _mark):
        entry = data["games"]["zzz"]
        assert entry["links"] == {}
        assert entry["items"][FESTIVAL]["accounts"] == {}


def test_AnUnknownGameIsRefused(api):
    assert api.post("/api/calendar/sources/clear", json={"game": "honkai"}).status_code == 422

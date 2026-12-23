"""Restoring the file Ultra's "Export for Automaton Manager" writes (tests/fixtures/UltraExport.json, made by Ultra's
own exporter from an invented data set): every section lands where the Manager keeps it, what Ultra marked done stays
done on the same HoYoLAB account that holds the game's UID in Ultra (never on another account of the game), and a
damaged export is refused before anything is written."""

import copy
import json
from pathlib import Path

import pytest
from conftest import LogIn, OfflineIcons
from FakeCalendarSources import EnneadPayload, FakeSources
from FakeHoyolab import ACCOUNT, FakeHoyolab
from fastapi.testclient import TestClient

from automaton_manager.hoyolab.NoteCards import AccountId
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig

EXPORT = json.loads((Path(__file__).parents[1] / "fixtures" / "UltraExport.json").read_text(encoding="utf-8"))
# the windows Ultra stored, so the source items are the same ones and still live
START = 1767225600
END = 2082758400

FESTIVAL = "zzz:events:101:Test Festival"
TOWER = "zzz:challenges:7:Trial Tower"
USER_ITEM = "zzz:file:manual:UserA1b2c3d4"
FAIR = "genshin:events:201:Spring Fair"
# the second account of Ultra's invented data set, the one it read Genshin from
GENSHIN_ACCOUNT = {"ltoken_v2": "invented-ltoken", "ltuid_v2": "100000077", "nickname": "Second",
                   "uids": {"genshin": "812345678"}}


def _Ennead(eventId: int, name: str, challenges=None) -> dict:
    events = [{"id": eventId, "name": name, "type_name": "ActivityTypeOther", "start_time": START, "end_time": END}]
    return EnneadPayload(events=events, challenges=challenges or [])


@pytest.fixture(name="config")
def ConfigFixture():
    return ServerConfig(agentToken="test-token", backupAuto=False)


@pytest.fixture(name="api")
def ApiFixture(tmp_path, config):
    tower = [{"id": 7, "name": "Trial Tower", "type_name": "ChallengeTypeChasm", "start_time": START, "end_time": END}]
    fakes = FakeSources(ennead={"zzz": _Ennead(101, "Test Festival", tower), "genshin": _Ennead(201, "Spring Fair")})
    app = CreateApp(config, tmp_path / "data", webDir=tmp_path / "no-web", calendarSources=fakes.Sources(),
                    iconFetcher=OfflineIcons, hoyolabApi=FakeHoyolab().Api(), pollNotes=False)
    with TestClient(app) as testClient:
        LogIn(testClient)
        testClient.post("/api/calendar/refresh")
        yield testClient


def _Restore(api, bundle, **body):
    return api.post("/api/backups/restore", json={"bundle": bundle, **body})


def _Rows(api, game, account=""):
    return {row["fileKey"]: row for row in api.get("/api/calendar").json()["items"][game]
            if (not row["preview"]) and (row.get("account", "") == account)}


def _Pair(api, *accounts):
    api.app.state.context.notes.accounts.MergeFromClient("client-a", list(accounts))


def test_ThePreviewReportsEverySectionAndWritesNothing(api):
    result = _Restore(api, EXPORT, dryRun=True).json()
    assert result["warnings"] == []
    assert result["counts"]["calendar"]["set"] == 4
    assert result["counts"]["links"] == {"set": 1}
    assert not _Rows(api, "zzz")[FESTIVAL]["done"]
    assert api.get("/api/links").json()["links"] == []


def test_WhatUltraMarkedDoneStaysDoneOnTheSameAccount(api):
    _Pair(api, ACCOUNT)
    assert _Restore(api, EXPORT).status_code == 200
    zzz = _Rows(api, "zzz", AccountId(ACCOUNT))
    assert zzz[FESTIVAL]["done"]
    assert zzz[TOWER]["snoozed"]
    assert (zzz[USER_ITEM]["name"], zzz[USER_ITEM]["recurring"]) == ("Invented weekly chore", True)
    api.post("/api/calendar/refresh")
    assert _Rows(api, "zzz", AccountId(ACCOUNT))[FESTIVAL]["done"]


def _TrackedIds(api, game):
    [entry] = [entry for entry in api.get("/api/calendar/accounts").json()["games"] if entry["key"] == game]
    return [account["id"] for account in entry["accounts"] if account["tracked"]]


def test_AnotherAccountOfTheGameGetsNoneOfIt(api, config):
    """ACCOUNT is Genshin's first account here, but Ultra read Genshin from GENSHIN_ACCOUNT."""
    config.notesCards = {"genshin:812345678": True}
    _Pair(api, ACCOUNT, GENSHIN_ACCOUNT)
    _Restore(api, EXPORT)
    api.put("/api/calendar/accounts", json={"game": "genshin", "account": AccountId(GENSHIN_ACCOUNT), "tracked": True})
    fair = _Rows(api, "genshin", AccountId(GENSHIN_ACCOUNT))[FAIR]
    assert (fair["name"], fair["done"]) == ("Renamed fair", True)
    assert not _Rows(api, "genshin", AccountId(ACCOUNT))[FAIR]["done"]


def test_TheManagersOwnAccountChoicesSurviveTheImport(api, config):
    """Ultra has no note card choices and no tracked accounts: the import leaves the manager's as they were."""
    _Pair(api, ACCOUNT, GENSHIN_ACCOUNT)
    config.notesCards = {"genshin:812345678": True}
    api.put("/api/calendar/accounts", json={"game": "genshin", "account": AccountId(GENSHIN_ACCOUNT), "tracked": True})
    _Restore(api, EXPORT)
    assert _TrackedIds(api, "genshin") == [AccountId(ACCOUNT), AccountId(GENSHIN_ACCOUNT)]
    assert config.notesCards == {"genshin:812345678": True}


def test_StateWaitsForItsAccountToBePaired(api):
    _Restore(api, EXPORT)
    assert not _Rows(api, "zzz")[FESTIVAL]["done"]
    # the user's own reminder is for that account only, so nobody sees it yet
    assert USER_ITEM not in _Rows(api, "zzz")
    _Pair(api, ACCOUNT)
    zzz = _Rows(api, "zzz", AccountId(ACCOUNT))
    assert zzz[FESTIVAL]["done"]
    assert USER_ITEM in zzz


def test_TheGeneralAndEachItemsOwnThresholdsArrive(api):
    _Restore(api, EXPORT)
    table = api.get("/api/thresholds").json()["thresholds"]
    assert (table["zzz"]["battery"]["red_h"], table["genshin"]["events"]["lead_h"]) == (3, 48)
    tower = _Rows(api, "zzz")[TOWER]
    assert (tower["redH"], tower["amberH"], tower["userEdited"]) == (5, 20, True)
    assert _Rows(api, "genshin")[FAIR]["leadH"] == 72
    # an Ennead refresh never overwrites an edited item
    api.post("/api/calendar/refresh")
    assert _Rows(api, "zzz")[TOWER]["redH"] == 5


def test_TheSettingsLandWhereTheManagerKeepsThem(api, config):
    _Restore(api, EXPORT)
    [link] = api.get("/api/links").json()["links"]
    assert (link["id"], link["gameLinks"]) == ("a1b2c3d4", {"zzz": "https://wiki.example/zzz"})
    assert api.get("/api/links/settings").json() == {"size": 28, "noteSize": 32, "restyle": False}
    games = api.get("/api/calendar/games").json()["games"]
    assert [(game["key"], game["enabled"], game["region"]) for game in games] == [
        ("zzz", True, "europe"), ("genshin", True, "europe"), ("hsr", False, "europe")]
    assert config.notesHidden == {"zzz": ["Ridu weekly"]}
    assert api.get("/api/calendar/interval").json() == {"hours": 4}
    assert api.get("/api/poll_interval").json() == {"seconds": 600}
    assert api.get("/api/run_timeouts").json() == {"launchTimeout": 2400, "stallTimeout": 900}


def test_ADamagedExportIsRefusedBeforeAnythingIsWritten(api):
    damaged = copy.deepcopy(EXPORT)
    damaged["sections"]["links"]["customLinks"] = "not a list"
    response = _Restore(api, damaged)
    assert response.status_code == 422
    assert not _Rows(api, "zzz")[FESTIVAL]["done"]
    assert api.get("/api/thresholds").json()["thresholds"]["zzz"]["battery"]["red_h"] == 2

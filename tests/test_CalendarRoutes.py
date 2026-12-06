"""The calendar routes end to end through the app, with fake sources so nothing reaches the network."""

import time

import pytest
from conftest import OFFLINE_SOURCES, LogIn, OfflineIcons
from FakeCalendarSources import DAY, AwDocument, EnneadPayload, FakeSources
from fastapi.testclient import TestClient

from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig

HOUR = 3600


def _Body(**changes):
    now = int(time.time())
    body = {"game": "zzz", "category": "reminder", "name": "Invented chore", "startTime": now - HOUR,
            "endTime": now + DAY}
    return {**body, **changes}


def _Rows(client):
    return {row["fileKey"]: row for row in client.get("/api/calendar").json()["items"]["zzz"] if not row["preview"]}


def test_TheCalendarIsCamelCaseWithEveryGame(client):
    body = client.get("/api/calendar").json()
    assert [game["key"] for game in body["games"]] == ["genshin", "zzz", "hsr"]
    assert body["games"][0]["region"] == "europe"
    assert body["banners"] == {"genshin": None, "zzz": None, "hsr": None}
    assert "categoryLabels" in body


def test_ACreateWithAClientKeyIsIdempotent(client):
    first = client.post("/api/calendar/items", json=_Body(key="zzz:file:manual:UserAbc"))
    again = client.post("/api/calendar/items", json=_Body(key="zzz:file:manual:UserAbc"))
    assert first.json() == {"key": "zzz:file:manual:UserAbc", "created": True}
    assert again.json() == {"key": "zzz:file:manual:UserAbc", "created": False}
    row = _Rows(client)["zzz:file:manual:UserAbc"]
    assert (row["origin"], row["userEdited"], row["revertable"]) == ("user", True, False)


def test_ACreateWithoutAKeyGetsOne(client):
    key = client.post("/api/calendar/items", json=_Body()).json()["key"]
    assert key.startswith("zzz:file:manual:User")


@pytest.mark.parametrize(("changes", "reason"), [
    ({"endTime": 0}, "endTime must be after startTime"),
    ({"icon": "Not An Icon"}, "is not an icon name"),
    ({"daysPerWeek": 8}, "less than or equal to 7"),
    ({"game": "starrail"}, "genshin"),
    ({"key": "hsr:file:manual:UserX"}, "does not start with zzz:"),
])
def test_ABadItemIsRefusedWithTheReason(client, changes, reason):
    response = client.post("/api/calendar/items", json=_Body(**changes))
    assert response.status_code in (409, 422)
    assert reason in response.text


def test_EditDoneSnoozeReminderAndDelete(client):
    key = client.post("/api/calendar/items", json=_Body()).json()["key"]
    edit = {key: value for key, value in _Body(name="Renamed").items() if key != "game"}
    assert client.put("/api/calendar/items", json={**edit, "key": key}).json() == {"key": key, "changed": True}
    assert client.post("/api/calendar/done", json={"key": key, "account": "", "done": True}).status_code == 200
    until = int(time.time()) + HOUR
    assert client.post("/api/calendar/snooze", json={"key": key, "account": "", "until": until}).status_code == 200
    assert client.put("/api/calendar/reminder", json={"key": key, "account": "", "days": 1}).status_code == 200
    row = _Rows(client)[key]
    assert (row["name"], row["done"], row["snoozedUntil"]) == ("Renamed", True, until)
    assert row["remindAt"] > time.time()
    assert client.request("DELETE", "/api/calendar/items", json={"key": key, "account": ""}).json() == {"action": "deleted"}
    assert key not in _Rows(client)


def test_AnUnknownKeyIs404(client):
    assert client.post("/api/calendar/done", json={"key": "zzz:nothing", "account": "", "done": True}).status_code == 404
    assert client.post("/api/calendar/revert", json={"key": "zzz:nothing"}).status_code == 404


def test_AZeroDayReminderIsRefusedNotClamped(client):
    key = client.post("/api/calendar/items", json=_Body()).json()["key"]
    assert client.put("/api/calendar/reminder", json={"key": key, "account": "", "days": 0}).status_code == 422
    assert client.post("/api/calendar/done", json={"key": key, "account": "", "done": True, "doneCount": 1}).status_code == 422


def test_RevertingAUserItemIsAConflict(client):
    key = client.post("/api/calendar/items", json=_Body()).json()["key"]
    response = client.post("/api/calendar/revert", json={"key": key})
    assert (response.status_code, response.json()["detail"]) == (409, "a user item has no original to revert to")


@pytest.fixture(name="sourced")
def SourcedClient(tmp_path):
    now = time.time()
    fakes = FakeSources(ennead={"zzz": EnneadPayload(now)}, automatonWorks={"zzz": AwDocument(now=now)})
    app = CreateApp(ServerConfig(agentToken="test-token"), tmp_path / "data", webDir=tmp_path / "no-web",
                    calendarSources=fakes.Sources(), iconFetcher=OfflineIcons)
    with TestClient(app) as testClient:
        yield LogIn(testClient)


def test_RefreshEditAndRevertASourceItem(sourced):
    rows = sourced.post("/api/calendar/refresh").json()["items"]["zzz"]
    [festival] = [row for row in rows if row["fileKey"] == "zzz:events:101:Test Festival"]
    edit = {"key": festival["fileKey"], "category": "event", "name": "Edited", "startTime": festival["baseStart"],
            "endTime": festival["baseEnd"]}
    assert sourced.put("/api/calendar/items", json=edit).json()["changed"]
    edited = _Rows(sourced)[festival["fileKey"]]
    assert (edited["editedFields"], edited["revertable"]) == (["name"], True)
    assert sourced.post("/api/calendar/revert", json={"key": festival["fileKey"]}).status_code == 200
    reverted = _Rows(sourced)[festival["fileKey"]]
    assert (reverted["name"], reverted["userEdited"], reverted["editedFields"]) == ("Test Festival", False, [])
    assert sourced.put("/api/calendar/items", json={**edit, "name": "Test Festival"}).json()["changed"] is False


def test_DiscrepanciesAreServed(sourced):
    sourced.post("/api/calendar/refresh")
    report = sourced.get("/api/calendar/discrepancies").json()
    assert report["zzz"]["matched"] == 1
    assert set(report["zzz"]) == {"checkedAt", "matched", "differentDates", "onlyEnnead", "onlyApi"}


def test_TheRegionIsSavedAndValidated(client, serverConfig):
    response = client.put("/api/calendar/games/hsr/region", json={"region": "america"})
    assert [game["region"] for game in response.json()["games"] if game["key"] == "hsr"] == ["america"]
    assert serverConfig.games["hsr"]["region"] == "america"
    assert client.put("/api/calendar/games/hsr/region", json={"region": "moon"}).status_code == 422
    assert client.put("/api/calendar/games/wuwa/region", json={"region": "asia"}).status_code == 422
    assert client.get("/api/calendar/games").json()["games"][2]["resetUtcOffsetHours"] == -5


def test_OnlyEnabledGamesShow(client, serverConfig):
    layout = [{"key": "hsr", "enabled": True}, {"key": "genshin", "enabled": False}, {"key": "zzz", "enabled": True}]
    response = client.put("/api/calendar/games", json={"games": layout})
    assert [(game["key"], game["enabled"]) for game in response.json()["games"]] == [
        ("hsr", True), ("genshin", False), ("zzz", True)]
    assert serverConfig.games["genshin"]["order"] == 1
    body = client.get("/api/calendar").json()
    assert [game["key"] for game in body["games"]] == ["hsr", "zzz"]
    assert sorted(body["banners"]) == ["hsr", "zzz"]


def test_TheGamesLayoutMustNameEveryGameOnce(client):
    twice = [{"key": "zzz", "enabled": True}, {"key": "zzz", "enabled": True}, {"key": "hsr", "enabled": True}]
    assert client.put("/api/calendar/games", json={"games": twice}).status_code == 422
    assert client.put("/api/calendar/games", json={"games": [{"key": "wuwa", "enabled": True}]}).status_code == 422


def test_OfflineSourcesLeaveTheCalendarUsable(tmp_path):
    with TestClient(CreateApp(ServerConfig(agentToken="test-token"), tmp_path / "data", webDir=tmp_path / "w",
                              calendarSources=OFFLINE_SOURCES, iconFetcher=OfflineIcons)) as offline:
        LogIn(offline)
        assert offline.post("/api/calendar/refresh").status_code == 200

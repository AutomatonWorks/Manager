"""Calendar source switches, filter rules (HIDE / MUTE) and "Same as..." links through the routes, the refresh, the
reminder pushes and the backups. The sources are fakes; nothing reaches the network."""

import time

import pytest
from conftest import LogIn, OfflineIcons
from FakeCalendarSources import DAY, HOUR, NOW, AwDocument, EnneadPayload, FakeSources
from fastapi.testclient import TestClient

from automaton_manager.eventcalendar import CalendarRules, Games, ItemEdits
from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.ReminderPush import TickAndPush
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig

FESTIVAL = "zzz:events:101:Test Festival"
HSR_FESTIVAL = "hsr:events:101:Test Festival"
CARD_GAME = "zzz:events:102:Card Clash: Heated Battle"
AW_CARD_GAME = "zzz:aw:events:tcg-heated-battle"
AW_FESTIVAL = "zzz:aw:events:test-festival"
BOUNTY = "zzz:aw:bounties:DataBounty"
USER_KEY = "zzz:file:manual:UserChore"


def _Sources(now):
    ennead = EnneadPayload(now, events=[
        {"id": 101, "name": "Test Festival", "start_time": int(now - DAY), "end_time": int(now + (10 * DAY))},
        {"id": 102, "name": "Card Clash: Heated Battle", "start_time": int(now - DAY),
         "end_time": int(now + (5 * DAY))}])
    events = [{"id": "test-festival", "title": "Test Festival", "start": {"utc": int(now - DAY)},
               "end": {"utc": int(now + (10 * DAY))}, "post_id": "1"},
              {"id": "tcg-heated-battle", "title": "\"Genius TCG\" Heated Battle Mode", "start": {"utc": int(now - DAY)},
               "end": {"utc": int(now + (5 * DAY))}, "post_id": "3"}]
    return FakeSources(ennead={"zzz": ennead, "hsr": EnneadPayload(now)},
                       automatonWorks={"zzz": AwDocument(now=now, events=events)})


@pytest.fixture(name="fakes")
def FakesFixture():
    return _Sources(time.time())


@pytest.fixture(name="config")
def ConfigFixture():
    return ServerConfig(agentToken="test-token", backupAuto=False)


@pytest.fixture(name="api")
def ApiFixture(tmp_path, fakes, config):
    app = CreateApp(config, tmp_path / "data", webDir=tmp_path / "no-web", calendarSources=fakes.Sources(),
                    iconFetcher=OfflineIcons)
    with TestClient(app) as testClient:
        LogIn(testClient)
        testClient.post("/api/calendar/refresh")
        yield testClient


def _Rows(api, game="zzz"):
    return {row["fileKey"]: row for row in api.get("/api/calendar").json()["items"][game] if not row["preview"]}


def _Rule(**changes):
    return {"game": "any", "source": "any", "category": "any", "match": "contains", "text": "tcg", "action": "hide",
            **changes}


def _AddUserItem(api, name="TCG night with friends"):
    now = int(time.time())
    api.post("/api/calendar/items", json={"game": "zzz", "key": USER_KEY, "category": "event", "name": name,
                                          "startTime": now - HOUR, "endTime": now + DAY})


def test_AHideRuleMarksItsRowsHiddenAndDeletingItShowsThemAgain(api):
    rule = api.post("/api/calendar/rules", json=_Rule()).json()["rule"]
    rows = _Rows(api)
    assert rows[AW_CARD_GAME]["hidden"] is True
    assert (rows[FESTIVAL]["hidden"], rows[FESTIVAL]["muted"]) == (False, False)
    assert api.delete(f"/api/calendar/rules/{rule['id']}").json() == {"ok": True}
    assert _Rows(api)[AW_CARD_GAME]["hidden"] is False


def test_ARuleMatchesTheNormalizedTitleOrARegexOnTheRawOne(api):
    api.post("/api/calendar/rules", json=_Rule(text="Genius-TCG"))
    api.post("/api/calendar/rules", json=_Rule(match="regex", text=r"^card clash:", action="mute"))
    rows = _Rows(api)
    assert rows[AW_CARD_GAME]["hidden"] is True
    assert (rows[CARD_GAME]["hidden"], rows[CARD_GAME]["muted"]) == (False, True)


def test_GameSourceAndCategoryNarrowARule(api):
    api.post("/api/calendar/rules", json=_Rule(game="hsr"))
    api.post("/api/calendar/rules", json=_Rule(source="ennead", text="heated battle"))
    api.post("/api/calendar/rules", json=_Rule(category="notice", text="data bounty"))
    rows = _Rows(api)
    assert rows[AW_CARD_GAME]["hidden"] is False
    assert rows[CARD_GAME]["hidden"] is True
    assert rows[BOUNTY]["hidden"] is False


def test_AUserItemIsOnlyCaughtByAUserOrAnyRule(api):
    _AddUserItem(api)
    api.post("/api/calendar/rules", json=_Rule(source="automatonworks"))
    assert _Rows(api)[USER_KEY]["hidden"] is False
    api.post("/api/calendar/rules", json=_Rule(source="user", action="mute"))
    assert (_Rows(api)[USER_KEY]["hidden"], _Rows(api)[USER_KEY]["muted"]) == (False, True)


def test_HideWinsOverMute(api):
    api.post("/api/calendar/rules", json=_Rule(action="mute"))
    api.post("/api/calendar/rules", json=_Rule())
    assert (_Rows(api)[AW_CARD_GAME]["hidden"], _Rows(api)[AW_CARD_GAME]["muted"]) == (True, False)


@pytest.mark.parametrize(("changes", "reason"), [
    ({"match": "regex", "text": "tcg("}, "invalid regex"),
    ({"match": "regex", "text": ""}, "the regex is empty"),
    ({"text": " -- "}, "at least one letter or digit"),
    ({"action": "delete"}, "hide"),
    ({"game": "wuwa"}, "genshin"),
])
def test_ABadRuleIsRefusedWithTheReason(api, changes, reason):
    response = api.post("/api/calendar/rules", json=_Rule(**changes))
    assert response.status_code == 422
    assert reason in response.text
    assert api.get("/api/calendar/rules").json() == {"rules": []}


def test_RulesAreCreatedOnceEditedAndDeleted(api):
    first = api.post("/api/calendar/rules", json=_Rule(id="r1")).json()
    again = api.post("/api/calendar/rules", json=_Rule(id="r1")).json()
    assert (first["created"], again["created"]) == (True, False)
    assert api.put("/api/calendar/rules/r1", json=_Rule(text="festival", action="mute")).status_code == 200
    assert api.get("/api/calendar/rules").json()["rules"] == [{**_Rule(text="festival", action="mute"), "id": "r1"}]
    assert _Rows(api)[FESTIVAL]["muted"] is True
    assert api.put("/api/calendar/rules/r1", json=_Rule(match="regex", text="[")).status_code == 422
    assert api.put("/api/calendar/rules/nope", json=_Rule()).status_code == 404
    assert api.delete("/api/calendar/rules/nope").status_code == 404


def test_ASourceSwitchedOffIsNotFetchedAndItsItemsHideUntilItIsBack(api, fakes, config):
    response = api.put("/api/calendar/sources/automatonworks", json={"enabled": False})
    assert response.json()["sources"]["automatonworks"]["enabled"] is False
    assert config.calendarSources == {"ennead": True, "automatonworks": False}
    assert (BOUNTY not in _Rows(api)) and (FESTIVAL in _Rows(api))
    fakes.calls.clear()
    api.post("/api/calendar/refresh")
    assert [game for source, game in fakes.calls if source == "aw"] == []
    assert ("ennead", "zzz") in fakes.calls
    api.put("/api/calendar/sources/automatonworks", json={"enabled": True})
    assert BOUNTY in _Rows(api)


def test_EnneadOffHidesItsItemsInEveryGameAndSkipsEveryFetch(api, fakes):
    assert HSR_FESTIVAL in _Rows(api, "hsr")
    api.put("/api/calendar/sources/ennead", json={"enabled": False})
    assert (FESTIVAL not in _Rows(api)) and (HSR_FESTIVAL not in _Rows(api, "hsr"))
    fakes.calls.clear()
    api.post("/api/calendar/refresh")
    assert [game for source, game in fakes.calls if source == "ennead"] == []
    api.put("/api/calendar/sources/ennead", json={"enabled": True})
    assert (FESTIVAL in _Rows(api)) and (HSR_FESTIVAL in _Rows(api, "hsr"))


def test_WithEnneadOffItsTwinsFromTheApiShow(api):
    assert AW_FESTIVAL not in _Rows(api)
    api.put("/api/calendar/sources/ennead", json={"enabled": False})
    rows = _Rows(api)
    assert (AW_FESTIVAL in rows) and (FESTIVAL not in rows)


def test_TheSourcesReportSumsEveryGame(api, fakes):
    _AddUserItem(api)
    report = api.get("/api/calendar/sources").json()["sources"]
    ennead = report["ennead"]
    assert ennead["okAt"] > 0
    assert ennead["shown"] == 3 + 2
    assert ennead["errors"] == [{"game": "genshin", "error": "no fake ennead data for genshin"}]
    assert [failure["game"] for failure in report["automatonworks"]["errors"]] == ["genshin", "hsr"]
    shownApi = report["automatonworks"]["shown"]
    api.post("/api/calendar/rules", json=_Rule())
    assert api.get("/api/calendar/sources").json()["sources"]["automatonworks"]["shown"] == shownApi - 1
    fakes.ennead["zzz"] = OSError("feed down")
    api.post("/api/calendar/refresh")
    failed = api.get("/api/calendar/sources").json()["sources"]["ennead"]
    assert failed["okAt"] >= ennead["okAt"]
    assert {"game": "zzz", "error": "feed down"} in failed["errors"]


def test_ASourceThatNeverFetchedHasNoFetchTimeAndAnErrorPerGame(tmp_path, config):
    app = CreateApp(config, tmp_path / "data", webDir=tmp_path / "no-web", calendarSources=FakeSources().Sources(),
                    iconFetcher=OfflineIcons)
    with TestClient(app) as testClient:
        LogIn(testClient)
        testClient.post("/api/calendar/refresh")
        ennead = testClient.get("/api/calendar/sources").json()["sources"]["ennead"]
    assert (ennead["okAt"], ennead["shown"]) == (None, 0)
    assert [failure["game"] for failure in ennead["errors"]] == ["genshin", "zzz", "hsr"]


def test_ASourceSwitchIsValidated(api):
    assert api.put("/api/calendar/sources/rss", json={"enabled": False}).status_code == 422
    assert api.put("/api/calendar/sources/zzz/ennead", json={"enabled": False}).status_code in (404, 405)


def test_ALinkHidesTheApiTwinSurvivesARefreshAndLeavesTheReport(api):
    before = api.get("/api/calendar/discrepancies").json()["zzz"]
    assert AW_CARD_GAME in [brief["key"] for brief in before["onlyApi"]]
    assert api.post("/api/calendar/links", json={"key": AW_CARD_GAME, "otherKey": CARD_GAME}).json() == {
        "linked": True}
    api.post("/api/calendar/refresh")
    rows = _Rows(api)
    assert AW_CARD_GAME not in rows
    assert rows[CARD_GAME]["twin"] == {"key": AW_CARD_GAME, "name": "\"Genius TCG\" Heated Battle Mode",
                                       "origin": "automatonworks", "linked": True}
    assert rows[FESTIVAL]["twin"]["linked"] is False
    after = api.get("/api/calendar/discrepancies").json()["zzz"]
    assert AW_CARD_GAME not in [brief["key"] for brief in after["onlyApi"]]
    assert CARD_GAME not in [brief["key"] for brief in after["onlyEnnead"]]
    assert after["matched"] == before["matched"] + 1
    assert api.request("DELETE", "/api/calendar/links", json={"key": CARD_GAME}).json() == {"ok": True}
    assert AW_CARD_GAME in _Rows(api)


@pytest.mark.parametrize(("key", "otherKey", "status"), [
    (AW_CARD_GAME, BOUNTY, 409),
    (CARD_GAME, FESTIVAL, 409),
    (AW_CARD_GAME, "zzz:events:999:Nothing", 404),
])
def test_ABadLinkIsRefused(api, key, otherKey, status):
    assert api.post("/api/calendar/links", json={"key": key, "otherKey": otherKey}).status_code == status


def test_AnItemIsLinkedOnce(api):
    api.post("/api/calendar/links", json={"key": AW_CARD_GAME, "otherKey": CARD_GAME})
    assert api.post("/api/calendar/links", json={"key": CARD_GAME, "otherKey": AW_CARD_GAME}).json() == {
        "linked": False}
    response = api.post("/api/calendar/links", json={"key": BOUNTY, "otherKey": CARD_GAME})
    assert (response.status_code, "already linked" in response.text) == (409, True)
    assert api.request("DELETE", "/api/calendar/links", json={"key": FESTIVAL}).status_code == 404


def test_SwitchesRulesAndLinksRoundTripThroughABackup(api):
    api.put("/api/calendar/sources/ennead", json={"enabled": False})
    api.post("/api/calendar/rules", json=_Rule(id="r1"))
    api.post("/api/calendar/links", json={"key": AW_CARD_GAME, "otherKey": CARD_GAME})
    bundle = api.get(f"/api/backups/{api.post('/api/backups').json()['name']}").json()
    section = bundle["sections"]["calendarFilters"]
    assert section["sources"] == {"ennead": False, "automatonworks": True}
    assert section["links"]["zzz"] == {AW_CARD_GAME: CARD_GAME}
    cleared = api.post("/api/backups/clear", json={"sections": ["calendarFilters"]}).json()
    assert cleared["counts"]["calendarFilters"] == {"off": 0, "rules": 0, "links": 0}
    assert api.get("/api/calendar/sources").json()["sources"]["ennead"]["enabled"] is True
    assert api.get("/api/calendar/rules").json() == {"rules": []}
    assert AW_CARD_GAME in _Rows(api)
    restored = api.post("/api/backups/restore", json={"bundle": bundle, "sections": ["calendarFilters"]}).json()
    assert restored == {"counts": {"calendarFilters": {"off": 1, "rules": 1, "links": 1}}, "warnings": []}
    assert api.get("/api/calendar/sources").json()["sources"]["ennead"]["enabled"] is False
    assert [rule["id"] for rule in api.get("/api/calendar/rules").json()["rules"]] == ["r1"]
    api.put("/api/calendar/sources/ennead", json={"enabled": True})
    assert AW_CARD_GAME not in _Rows(api)


def test_ABadFiltersSectionIsSkippedWithWarnings(api):
    section = {"sources": {"ennead": "no", "rss": True, "zzz": {"ennead": False}},
               "rules": [_Rule(id="ok"), _Rule(id="bad", match="regex", text="("), {"id": "short"}],
               "links": {"zzz": {AW_CARD_GAME: CARD_GAME, BOUNTY: "zzz:events:999:Gone"}, "wuwa": {}}}
    bundle = {"kind": "automaton-manager-backup", "version": 2, "sections": {"calendarFilters": section}}
    result = api.post("/api/backups/restore", json={"bundle": bundle, "sections": ["calendarFilters"]}).json()
    assert result["counts"]["calendarFilters"] == {"off": 0, "rules": 1, "links": 1}
    warnings = " | ".join(result["warnings"])
    for text in ("3 calendar source switch(es) skipped", "2 filter rule(s) skipped", "2 'Same as' link(s) skipped"):
        assert text in warnings
    bad = {**bundle, "sections": {"calendarFilters": {"rules": {}}}}
    assert api.post("/api/backups/restore", json={"bundle": bad}).status_code == 422


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> float:
        return self.now


@pytest.fixture(name="service")
def ServiceFixture(dataDir):
    return CalendarService(dataDir, Games.DefaultGameSettings(), lambda: None, _Sources(NOW).Sources(), clock=Clock())


def _DueItem(service, name, game="zzz"):
    fields = {"name": name, "category": "event", "start_time": NOW + HOUR, "end_time": NOW + DAY,
              "accounts": {"": {"remind_at": NOW - 1}}}
    return service.Edit(lambda data: ItemEdits.CreateUserItem(data, game, fields)[0])


def _Pushed(service):
    pushed = []
    TickAndPush(service, lambda title, body: pushed.append(body) or 1)
    return pushed


def test_HiddenAndMutedItemsNeverPushButStayDue(service):
    service.Edit(lambda data: CalendarRules.AddRule(data, {**_Rule(text="tcg"), "id": "h"}))
    service.Edit(lambda data: CalendarRules.AddRule(data, {**_Rule(text="quiet", action="mute"), "id": "m"}))
    hidden = _DueItem(service, "TCG cup")
    muted = _DueItem(service, "Quiet stroll")
    _DueItem(service, "Loud parade")
    assert _Pushed(service) == ["Loud parade"]
    rows = {row["file_key"]: row for row in service.Payload()["items"]["zzz"]}
    assert rows[hidden]["reminder_due"] and rows[muted]["reminder_due"]
    assert rows[muted]["muted"] and not rows[muted]["hidden"]


def test_AnItemOfASourceSwitchedOffNeverPushes(service):
    key = _DueItem(service, "Api parade")
    service.Edit(lambda data: ItemEdits.GetItem(data, key).update(origin="automatonworks"))
    service.SetSource("automatonworks", False)
    assert _Pushed(service) == []
    assert key not in [row["file_key"] for row in service.Payload()["items"]["zzz"]]

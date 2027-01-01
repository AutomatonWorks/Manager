"""Settings > General > Backup through the routes: back up now, the stored files, restore (the source cache under the
user's edits survives), the strict checks on an untrusted bundle, clear, the automatic schedule, and the calendar
refresh interval it backs up."""

import os
import time

import pytest
from conftest import LogIn, OfflineIcons
from FakeCalendarSources import DAY, HOUR, AwDocument, EnneadPayload, FakeSources
from fastapi.testclient import TestClient

from automaton_manager.backups.BackupFiles import BackupsDir
from automaton_manager.backups.BackupSchedule import BackupSchedule
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig

FESTIVAL = "zzz:events:101:Test Festival"
USER_KEY = "zzz:file:manual:UserAbc"
LINK = {"name": "Wiki", "url": "https://wiki.example/", "favicon": "https://wiki.example/icon.png",
        "type": "information"}


@pytest.fixture(name="config")
def ConfigFixture():
    # no automatic backup at start: the tests count the stored files
    return ServerConfig(agentToken="test-token", backupAuto=False)


@pytest.fixture(name="app")
def AppFixture(tmp_path, config):
    now = time.time()
    fakes = FakeSources(ennead={"zzz": EnneadPayload(now)}, automatonWorks={"zzz": AwDocument(now=now)})
    return CreateApp(config, tmp_path / "data", webDir=tmp_path / "no-web", calendarSources=fakes.Sources(),
                     iconFetcher=OfflineIcons)


@pytest.fixture(name="api")
def ApiFixture(app):
    with TestClient(app) as testClient:
        LogIn(testClient)
        testClient.post("/api/calendar/refresh")
        yield testClient


def _Rows(api):
    return {row["fileKey"]: row for row in api.get("/api/calendar").json()["items"]["zzz"] if not row["preview"]}


def _AddUserItem(api, key=USER_KEY, name="Invented chore"):
    now = int(time.time())
    api.post("/api/calendar/items", json={"game": "zzz", "key": key, "category": "reminder", "name": name,
                                          "startTime": now - HOUR, "endTime": now + DAY})


def _EditFestival(api, name):
    festival = _Rows(api)[FESTIVAL]
    api.put("/api/calendar/items", json={"key": FESTIVAL, "category": "event", "name": name,
                                         "startTime": festival["baseStart"], "endTime": festival["baseEnd"]})


def _Thresholds(api, leadH):
    table = api.get("/api/thresholds").json()["thresholds"]
    table["zzz"]["events"]["lead_h"] = leadH
    api.put("/api/thresholds", json={"thresholds": table})


def _BuildState(api):
    _AddUserItem(api)
    _EditFestival(api, "Edited festival")
    api.post("/api/links", json=LINK)
    api.put("/api/links/settings", json={"size": 32, "noteSize": 40, "restyle": False})
    _Thresholds(api, 60)
    api.put("/api/calendar/games", json={"games": [{"key": "hsr", "enabled": True}, {"key": "genshin", "enabled": False},
                                                   {"key": "zzz", "enabled": True}]})
    api.put("/api/calendar/interval", json={"hours": 3})


def _Restore(api, bundle, **body):
    return api.post("/api/backups/restore", json={"bundle": bundle, **body})


def test_BackUpNowStoresEverySectionAsVersion2(api):
    _BuildState(api)
    name = api.post("/api/backups").json()["name"]
    [listed] = api.get("/api/backups").json()["backups"]
    assert (listed["name"], listed["origin"]) == (name, "manual")
    bundle = api.get(f"/api/backups/{name}").json()
    assert (bundle["kind"], bundle["version"]) == ("automaton-manager-backup", 2)
    sections = bundle["sections"]
    assert list(sections) == ["calendar", "calendarFilters", "links", "thresholds", "games", "notes", "prefs",
                              "schedules", "queuePresets"]
    assert sorted(item["key"] for item in sections["calendar"]["items"]) == [FESTIVAL, USER_KEY]
    assert all("upstream" not in item for item in sections["calendar"]["items"])
    assert [link["name"] for link in sections["links"]["customLinks"]] == ["Wiki"]
    assert (sections["links"]["linkIconSize"], sections["links"]["noteLinkIconSize"],
            sections["links"]["linkIconRestyle"]) == (32, 40, False)
    assert sections["thresholds"] == {"thresholds": {"zzz": {"events": {"lead_h": 60}}}}
    assert sections["games"]["games"]["genshin"] == {"order": 1, "enabled": False}
    assert sections["prefs"] == {"calendarPollHours": 3, "managerPollInterval": 300, "launchTimeout": 1800,
                                 "stallTimeout": 600}


def test_RestorePutsEverythingBackAndKeepsTheSourceCache(api, config):
    _BuildState(api)
    bundle = api.get(f"/api/backups/{api.post('/api/backups').json()['name']}").json()
    api.post("/api/backups/clear", json={})
    _AddUserItem(api, key="zzz:file:manual:UserLater", name="Made after the backup")

    result = _Restore(api, bundle).json()
    assert result["counts"]["calendar"] == {"set": 2, "removed": 1, "reset": 0}
    rows = _Rows(api)
    assert "zzz:file:manual:UserLater" not in rows
    assert rows[USER_KEY]["name"] == "Invented chore"
    assert (rows[FESTIVAL]["name"], rows[FESTIVAL]["editedFields"]) == ("Edited festival", ["name"])
    # the source's own copy survived the restore, so the edit can still be reverted
    assert api.post("/api/calendar/revert", json={"key": FESTIVAL}).status_code == 200
    assert _Rows(api)[FESTIVAL]["name"] == "Test Festival"
    assert [link["name"] for link in api.get("/api/links").json()["links"]] == ["Wiki"]
    assert api.get("/api/links/settings").json() == {"size": 32, "noteSize": 40, "restyle": False}
    assert api.get("/api/thresholds").json()["thresholds"]["zzz"]["events"]["lead_h"] == 60
    games = api.get("/api/calendar/games").json()["games"]
    assert [(game["key"], game["enabled"]) for game in games] == [("hsr", True), ("genshin", False), ("zzz", True)]
    assert api.get("/api/calendar/interval").json() == {"hours": 3}
    assert config.calendarPollHours == 3


def test_ASourceItemMissingFromTheBundleLosesOnlyTheUserLayer(api):
    bundle = api.get(f"/api/backups/{api.post('/api/backups').json()['name']}").json()
    _EditFestival(api, "Edited later")
    api.post("/api/calendar/done", json={"key": FESTIVAL, "account": "", "done": True})
    result = _Restore(api, bundle, sections=["calendar"]).json()
    assert result["counts"]["calendar"] == {"set": 0, "removed": 0, "reset": 1}
    festival = _Rows(api)[FESTIVAL]
    assert (festival["name"], festival["done"], festival["userEdited"]) == ("Test Festival", False, False)


def test_ADryRunReportsWithoutWriting(api):
    _BuildState(api)
    bundle = api.get(f"/api/backups/{api.post('/api/backups').json()['name']}").json()
    _AddUserItem(api, key="zzz:file:manual:UserLater")
    preview = _Restore(api, bundle, dryRun=True).json()
    assert preview["counts"]["calendar"]["removed"] == 1
    assert "zzz:file:manual:UserLater" in _Rows(api)
    cleared = api.post("/api/backups/clear", json={"dryRun": True}).json()
    assert cleared["counts"]["links"] == {"set": 0}
    assert len(api.get("/api/links").json()["links"]) == 1


def test_OnlyTheChosenSectionsAreRestored(api):
    _BuildState(api)
    bundle = api.get(f"/api/backups/{api.post('/api/backups').json()['name']}").json()
    api.post("/api/backups/clear", json={})
    assert list(_Restore(api, bundle, sections=["links"]).json()["counts"]) == ["links"]
    assert len(api.get("/api/links").json()["links"]) == 1
    assert api.get("/api/thresholds").json()["thresholds"]["zzz"]["events"]["lead_h"] == 48


@pytest.mark.parametrize(("bundle", "reason"), [
    ({"kind": "automaton-manager-backup", "version": 1, "sections": {}}, "old Ultra manager"),
    ({"kind": "something-else", "version": 2}, "not an Automaton Manager backup"),
    ({"kind": "automaton-manager-backup", "version": "2"}, "must be an integer"),
    ({"kind": "automaton-manager-backup", "version": 2, "sections": []}, "sections must be an object"),
    ({"kind": "automaton-manager-backup", "version": 2, "sections": {"links": "x"}}, "'links' must be an object"),
    ({"kind": "automaton-manager-backup", "version": 2, "sections": {"calendar": {"items": {}}}}, "must be a list"),
    ({"kind": "automaton-manager-backup", "version": 2, "sections": {"games": {"games": []}}}, "must be an object"),
])
def test_AMalformedBundleIsRefusedBeforeAnythingIsWritten(api, bundle, reason):
    _AddUserItem(api)
    response = _Restore(api, bundle)
    assert response.status_code == 422
    assert reason in response.json()["detail"]
    assert USER_KEY in _Rows(api)


def test_AnUnknownSectionIsRefused(api):
    response = api.post("/api/backups/clear", json={"sections": ["macros"]})
    assert (response.status_code, response.json()["detail"]) == (422, "unknown backup section(s): macros")


def _Bundle(**sections):
    return {"kind": "automaton-manager-backup", "version": 2, "sections": sections}


def test_QueuePresetsSurviveClearAndRestoreWithoutChangingTheStagedQueue(api):
    path = "/api/clients/laptop/queue_presets"
    step = {"automaton": "ZZZ", "account": "2", "accountName": "Alt", "mode": "farm", "onFinish": "close",
            "waitForUser": True, "label": "Stage", "preset": {"account": "2", "values": {"key": "value"}}}
    steps = [step, {**step, "disabled": True}]
    edit = {"name": " Evening ", "previous": None, "steps": steps}
    assert api.put(path, json=edit).json() == {"Evening": steps}
    assert api.put(path, json={**edit, "name": "Morning", "steps": [step]}).status_code == 200
    assert api.get("/api/clients/other/queue_presets").json() == {}
    api.put("/api/dashboard_state/laptop", json={"queue": [step]})
    assert "queuePresets" not in api.get("/api/dashboard_state").json()["clients"]["laptop"]
    bundle = api.get(f"/api/backups/{api.post('/api/backups').json()['name']}").json()
    expected = {"Evening": steps, "Morning": [step]}
    assert bundle["sections"]["queuePresets"] == {"clients": {"laptop": expected}}
    sections = ["queuePresets"]
    api.post("/api/backups/clear", json={"sections": sections})
    assert _Restore(api, bundle, sections=sections, dryRun=True).json()["counts"]["queuePresets"] == {"set": 2}
    assert api.get(path).json() == {}
    assert _Restore(api, bundle, sections=sections).status_code == 200
    assert _Restore(api, _Bundle(), sections=sections).status_code == 200
    assert api.get(path).json() == expected
    assert api.get("/api/dashboard_state").json()["clients"]["laptop"]["queue"] == [step]


def test_QueuePresetEditsRejectStaleOrInvalidSteps(api):
    path = "/api/clients/pc/queue_presets"
    steps = [{"automaton": "ZZZ", "mode": "dailies", "onFinish": "none"}]
    edit = {"name": "Morning", "previous": None, "steps": steps}
    assert api.put(path, json=edit).status_code == 200
    assert api.put(path, json=edit).status_code == 409
    assert api.put(path, json={**edit, "previous": steps, "steps": []}).status_code == 400
    assert api.put(path, json={**edit, "previous": steps, "steps": steps * 2}).status_code == 200
    assert api.put(path, json={**edit, "previous": steps, "steps": None}).status_code == 409
    bad = _Bundle(queuePresets={"clients": {"pc": {"Bad": [{"macro": "mail"}]}}})
    assert _Restore(api, bad).status_code == 422
    assert api.get(path).json() == {"Morning": steps * 2}
    assert api.put(path, json={**edit, "previous": steps * 2, "steps": None}).json() == {}


def test_UnsafeAndMalformedRowsAreDroppedWithWarnings(api):
    now = int(time.time())
    good = {"key": "zzz:file:manual:UserOk", "game": "zzz", "name": "Fine", "start_time": now, "end_time": now + DAY,
            "icon": "<script>"}
    items = [good, {"key": "hsr:x", "game": "zzz"}, {"key": "zzz:y", "game": "zzz", "repeat_days": "3"},
             {"key": "zzz:z", "game": "zzz", "origin": "hacked"}, "not an item"]
    links = [{"id": "a1", "name": "Bad", "url": "javascript:alert(1)", "favicon": "data:x", "type": "weird",
              "gameLinks": {"zzz": "file:///etc", "wuwa": "https://x.example/"}},
             {"id": "../escape", "name": "Path"}, {"name": "No id"}]
    thresholds = {"zzz": {"events": {"lead_h": 60, "warn_pct": 500, "green": False}, "nope": {"red_h": 5}},
                  "wuwa": {"events": {"lead_h": 1}}}
    bundle = _Bundle(calendar={"items": items}, links={"customLinks": links, "linkIconSize": 500},
                     thresholds={"thresholds": thresholds}, games={"games": {"zzz": {"region": "moon"}, "wuwa": {}}},
                     prefs={"calendarPollHours": "often"})
    result = _Restore(api, bundle).json()
    assert result["counts"]["calendar"]["set"] == 1
    assert _Rows(api)["zzz:file:manual:UserOk"]["icon"] == ""
    [link] = api.get("/api/links").json()["links"]
    assert (link["url"], link["favicon"], link["type"], link["gameLinks"]) == ("", "", "", {"zzz": ""})
    assert api.get("/api/links/settings").json()["size"] == 64
    assert api.get("/api/thresholds").json()["thresholds"]["zzz"]["events"]["lead_h"] == 60
    assert api.get("/api/calendar/games").json()["games"][1]["region"] == "europe"
    assert api.get("/api/calendar/interval").json() == {"hours": 6}
    warnings = " | ".join(result["warnings"])
    for text in ("4 calendar item(s) skipped", "2 link(s) skipped", "4 alert threshold(s) skipped",
                 "game 'wuwa' skipped", "pref 'calendarPollHours' skipped"):
        assert text in warnings


@pytest.mark.parametrize("repeatDays", [7.0, 1.5])
def test_ARepeatTheApiAcceptsIsRestored(api, repeatDays):
    now = int(time.time())
    item = {"key": USER_KEY, "game": "zzz", "name": "Fine", "start_time": now, "end_time": now + DAY,
            "repeat_days": repeatDays}
    assert _Restore(api, _Bundle(calendar={"items": [item]})).json()["counts"]["calendar"]["set"] == 1
    assert _Rows(api)[USER_KEY]["repeatDays"] == repeatDays


def test_ARejectedRowDoesNotDeleteTheStoredItem(api):
    _AddUserItem(api)
    result = _Restore(api, _Bundle(calendar={"items": [{"key": USER_KEY, "game": "zzz", "repeat_days": "3"}]})).json()
    assert result["counts"]["calendar"] == {"set": 0, "removed": 0, "reset": 0}
    assert _Rows(api)[USER_KEY]["name"] == "Invented chore"


def test_ANewerBundleIsRestoredWithAWarning(api):
    result = _Restore(api, {**_Bundle(prefs={"calendarPollHours": 2}), "version": 3}).json()
    assert "newer than this manager supports" in result["warnings"][0]
    assert api.get("/api/calendar/interval").json() == {"hours": 2}


def test_ClearPutsEverySectionBackToItsDefaults(api):
    _BuildState(api)
    result = api.post("/api/backups/clear", json={}).json()
    assert result["counts"]["calendar"] == {"set": 0, "removed": 1, "reset": 1}
    rows = _Rows(api)
    assert (USER_KEY not in rows) and (rows[FESTIVAL]["name"] == "Test Festival")
    assert api.get("/api/links").json()["links"] == []
    assert api.get("/api/links/settings").json() == {"size": 20, "noteSize": 32, "restyle": True}
    assert api.get("/api/thresholds").json()["thresholds"]["zzz"]["events"]["lead_h"] == 48
    games = api.get("/api/calendar/games").json()["games"]
    assert [(game["key"], game["enabled"], game["region"]) for game in games] == [
        ("genshin", True, "europe"), ("zzz", True, "europe"), ("hsr", True, "europe")]
    assert api.get("/api/calendar/interval").json() == {"hours": 6}


@pytest.mark.parametrize(("name", "status"), [("..%5Cserver.json", 400), ("server.json", 400),
                                              ("automaton-manager-backup_none.json", 404)])
def test_OnlyFilesInTheBackupsFolderCanBeRead(api, name, status):
    assert api.get(f"/api/backups/{name}").status_code == status


def test_TheScheduleIsClampedAndTurningItOnBacksUpAtOnce(api, config):
    config.backupAutoLast = 123.0
    body = api.put("/api/backups/settings", json={"auto": True, "intervalHours": 0, "keep": 5000}).json()
    assert body == {"auto": True, "intervalHours": 1, "keep": 999, "last": 0.0}
    assert api.get("/api/backups/settings").json() == body


def test_TheScheduleBacksUpWhenDueAndPrunesOnlyAutomaticOnes(app, config):
    context = app.state.context
    clock = [1_000_000.0]
    schedule = BackupSchedule(context, clock=lambda: clock[0])
    with TestClient(app) as api:
        LogIn(api)
        api.post("/api/backups")
        api.put("/api/backups/settings", json={"auto": True, "intervalHours": 2, "keep": 2})
        names = []
        for _step in range(3):
            names.append(schedule.Tick())
            assert schedule.Tick() is None
            # pruning goes by file time, and files written this close together can share it
            os.utime(BackupsDir(context.dataDir) / names[-1], (clock[0], clock[0]))
            clock[0] += 2 * HOUR
        backups = api.get("/api/backups").json()["backups"]
    assert [backup["origin"] for backup in backups].count("manual") == 1
    assert sorted(backup["name"] for backup in backups if backup["origin"] == "auto") == sorted(names[1:])
    assert config.backupAutoLast == clock[0] - (2 * HOUR)


def test_AScheduleThatIsOffWritesNothing(app):
    assert BackupSchedule(app.state.context).Tick() is None


def test_TheCalendarIntervalIsSavedAndBounded(api, config, tmp_path):
    assert api.get("/api/calendar/interval").json() == {"hours": 6}
    assert api.put("/api/calendar/interval", json={"hours": 2}).json() == {"hours": 2}
    assert ServerConfig.Load(tmp_path / "data").calendarPollHours == 2
    assert api.put("/api/calendar/interval", json={"hours": 0}).status_code == 422
    assert api.put("/api/calendar/interval", json={"hours": 500}).status_code == 422
    assert config.calendarPollHours == 2

"""The HoYoLAB notes on the server: the poll cycle (which games, the cache, escalation and milestone pushes), the
accounts an agent pushes (encrypted, merged per client, gone with a login reset, never shown), and the routes with
Ultra's paths and payloads. HoYoLAB is the invented one in FakeHoyolab; no push reaches the network."""

from __future__ import annotations

import json
import threading
import time

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_TOKEN, OFFLINE_SOURCES, LogIn, OfflineIcons, OfflinePages, OfflinePush
from FakeHoyolab import ACCOUNT, LTOKEN, LTUID, ZZZ_UID, CardOf, FakeHoyolab, GenshinNote, ZzzNote
from fastapi.testclient import TestClient

from automaton_manager.auth.Reset import ResetLogin
from automaton_manager.hoyolab.AccountStore import AccountStore
from automaton_manager.hoyolab.GameServers import GAMES, REGION_NOT_SUPPORTED
from automaton_manager.hoyolab.NotesService import NotesService
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.shared import WireProtocol

AUTH = {"Authorization": f"Bearer {FAKE_TOKEN}"}
ZZZ_URL = GAMES["zzz"]["baseUrl"]


class Pushes(list):
    def __init__(self) -> None:
        super().__init__()
        self.closed: list[str] = []

    def Close(self, tags: list[str]) -> None:
        self.closed += tags

    def Notify(self, title: str, body: str, tag: str) -> int:
        self.append((title, body, tag))
        return 1


@pytest.fixture(name="hoyolab")
def HoyolabFixture() -> FakeHoyolab:
    return FakeHoyolab(notes={"zzz": ZzzNote(), "genshin": GenshinNote(), "hsr": RuntimeError("invented outage")},
                       cards={"zzz": {"nickname": "Tester", "level": 50, "region_name": "Europe"}})


@pytest.fixture(name="pushes")
def PushesFixture() -> Pushes:
    return Pushes()


@pytest.fixture(name="service")
def ServiceFixture(dataDir, hoyolab, pushes) -> NotesService:
    notes = NotesService(dataDir, ServerConfig(), hoyolab.Api(), pushes.Notify, pushes.Close)
    notes.accounts.MergeFromClient("client-a", [ACCOUNT])
    return notes


@pytest.fixture(name="api")
def ApiFixture(serverConfig, dataDir, hoyolab):
    app = CreateApp(serverConfig, dataDir, webDir=dataDir / "no-web", calendarSources=OFFLINE_SOURCES,
                    iconFetcher=OfflineIcons, pageFetcher=OfflinePages, pushPost=OfflinePush,
                    hoyolabApi=hoyolab.Api(), pollNotes=False)
    with TestClient(app) as testClient:
        app.state.context.notes.accounts.MergeFromClient("client-a", [ACCOUNT])
        yield LogIn(testClient)


def _Bodies(pushes: Pushes) -> list[str]:
    return [body for _title, body, tag in pushes]


# ---- the poll cycle ----

def test_TheFirstLookIsQuietAndARiseIsPushed(service, hoyolab, pushes):
    service.RefreshOnce()
    assert pushes == []
    hoyolab.notes["zzz"] = ZzzNote(restore=3600)
    service.RefreshOnce()
    [(title, body, _tag)] = pushes
    assert title == "Zenless Zone Zero notice"
    assert body.startswith("Battery: 100/240 (1h 00m - ")


def test_AFullBatteryReplacesItsEarlierWarning(service, hoyolab, pushes):
    service.RefreshOnce()
    hoyolab.notes["zzz"] = ZzzNote(restore=3600, current=220)
    service.RefreshOnce()
    hoyolab.notes["zzz"] = ZzzNote(restore=0, current=240)
    service.RefreshOnce()
    assert [tag for title, body, tag in pushes] == [f"note:{CardOf('zzz')}:Battery"] * 2


def test_SimultaneousMilestonesHaveIndependentTags(service, hoyolab, pushes):
    service.RefreshOnce()
    hoyolab.notes["genshin"] = GenshinNote(resin_recovery_time=0, home_coin_recovery_time=0)
    service.RefreshOnce()
    card = CardOf("genshin")
    assert {tag for title, body, tag in pushes} == {f"note:{card}:Resin", f"note:{card}:Realm coins"}


def test_AFullResourceIsPushedOnceAsItsMilestone(service, hoyolab, pushes):
    service.RefreshOnce()
    hoyolab.notes["zzz"] = ZzzNote(restore=0, current=240)
    service.RefreshOnce()
    assert _Bodies(pushes) == ["Battery is full (240/240)"]
    service.RefreshOnce()
    assert len(pushes) == 1


def test_SpendingAFullResourceClosesItsNotification(service, hoyolab, pushes):
    service.RefreshOnce()
    hoyolab.notes["zzz"] = ZzzNote(restore=0, current=240)
    service.RefreshOnce()
    service.RefreshOnce()
    assert pushes.closed == []
    # partly spent: still close to full, but "is full" no longer holds
    hoyolab.notes["zzz"] = ZzzNote(restore=3600, current=220)
    service.RefreshOnce()
    service.RefreshOnce()
    assert pushes.closed == [f"note:{CardOf('zzz')}:Battery"]
    assert len(pushes) == 1


def test_OnlyTheSpentResourcesNotificationIsClosed(service, hoyolab, pushes):
    service.RefreshOnce()
    hoyolab.notes["genshin"] = GenshinNote(resin_recovery_time=0, home_coin_recovery_time=0)
    service.RefreshOnce()
    hoyolab.notes["genshin"] = GenshinNote(home_coin_recovery_time=0)
    service.RefreshOnce()
    assert pushes.closed == [f"note:{CardOf('genshin')}:Resin"]


def test_ANotificationSentBeforeARestartIsStillClosed(service, hoyolab, pushes, dataDir):
    service.RefreshOnce()
    hoyolab.notes["zzz"] = ZzzNote(restore=0, current=240)
    service.RefreshOnce()
    restarted = NotesService(dataDir, ServerConfig(), hoyolab.Api(), pushes.Notify, pushes.Close)
    restarted.RefreshOnce()
    assert pushes.closed == []
    hoyolab.notes["zzz"] = ZzzNote()
    restarted.RefreshOnce()
    assert pushes.closed == [f"note:{CardOf('zzz')}:Battery"]


def test_AFailedFetchClosesNothing(service, hoyolab, pushes):
    service.RefreshOnce()
    hoyolab.notes["zzz"] = ZzzNote(restore=0, current=240)
    service.RefreshOnce()
    hoyolab.notes["zzz"] = OSError("invented outage")
    service.RefreshOnce()
    assert pushes.closed == []


def test_AHiddenLineIsNeitherShownNorPushed(service, hoyolab, pushes):
    service.config.notesHidden = {"zzz": ["Battery"]}
    service.RefreshOnce()
    hoyolab.notes["zzz"] = ZzzNote(restore=0, current=240)
    service.RefreshOnce()
    assert pushes == []


def test_OnlyEnabledUnmutedGamesWithAnEnabledAccountArePolled(service, hoyolab):
    service.config.mutedGames = ["hsr"]
    service.config.games["genshin"]["enabled"] = False
    result = service.RefreshOnce()
    assert set(result["notes"]) == {CardOf("zzz")}
    service.accounts.MergeFromClient("client-a", [ACCOUNT | {"enabled": ["genshin"]}])
    hoyolab.calls.clear()
    assert service.RefreshOnce()["notes"] == {}
    assert hoyolab.calls == []


def test_AFailedFetchFallsBackToTheLastGoodNoteWithoutPushing(service, hoyolab, pushes):
    service.RefreshOnce()
    hoyolab.notes["zzz"] = OSError("invented outage")
    note = service.RefreshOnce()["notes"][CardOf("zzz")]
    assert note["data"]["energy"]["restore"] == 40000
    assert note["stale"] > 0
    assert service.RefreshOnce()["notes"][CardOf("hsr")] == {"error": "invented outage"}
    assert pushes == []


def test_AChinaUidIsNeverRequested(service, hoyolab):
    service.accounts.MergeFromClient("client-a", [ACCOUNT | {"uids": {"zzz": "10000000"}}])
    assert service.RefreshOnce()["notes"]["zzz:10000000"] == {"error": REGION_NOT_SUPPORTED}
    assert not any(url == ZZZ_URL for url, *_rest in hoyolab.calls)


def test_ARefreshAskedDuringACycleGetsTheNextOne(service, hoyolab):
    service.RefreshOnce()
    started, release = threading.Event(), threading.Event()
    original = hoyolab.notes["zzz"]

    def Slow():
        started.set()
        release.wait(5)
        return original

    hoyolab.notes["zzz"] = Slow
    first = threading.Thread(target=service.RefreshOnce)
    first.start()
    assert started.wait(5)
    hoyolab.notes["zzz"] = ZzzNote(restore=7)
    results = []
    waiter = threading.Thread(target=lambda: results.append(service.RefreshOnce()))
    waiter.start()
    release.set()
    first.join(5)
    waiter.join(5)
    assert results[0]["notes"][CardOf("zzz")]["data"]["energy"]["restore"] == 7


# ---- accounts ----

def test_APushReplacesThatClientsSetAndAnEmptyOneIsRefused(dataDir):
    store = AccountStore(dataDir)
    other = {"ltoken_v2": "invented-other", "ltuid_v2": "100000077", "uids": {"hsr": "700000077"}}
    store.MergeFromClient("client-a", [ACCOUNT])
    store.MergeFromClient("client-b", [other])
    store.MergeFromClient("client-a", [])
    assert sorted(account["ltuid_v2"] for account in store.Load()) == sorted([LTUID, "100000077"])
    store.MergeFromClient("client-a", [ACCOUNT | {"nickname": "Renamed"}, ACCOUNT | {"nickname": "Twice"}])
    assert [account.get("nickname") for account in store.Load() if account["ltuid_v2"] == LTUID] == ["Twice"]
    assert store.MergeFromClient("client-a", [], saved=True) is True
    assert [account["ltuid_v2"] for account in store.Load()] == ["100000077"]


def test_AccountsAreEncryptedOnDiskAndGoWithALoginReset(service, dataDir):
    for path in dataDir.rglob("*"):
        if path.is_file():
            assert LTOKEN.encode() not in path.read_bytes(), path
    ResetLogin(dataDir)
    assert AccountStore(dataDir).Load() == []


def test_AnAgentsAccountsArriveOverTheSocketAndTheirTokensNeverShow(api, dataDir):
    with api.websocket_connect("/ws/agent", headers=AUTH) as socket:
        socket.send_text(WireProtocol.Encode(WireProtocol.HELLO, {
            "protocol": WireProtocol.PROTOCOL_VERSION, "clientId": FAKE_CLIENT_ID, "name": "TEST-PC-01",
            "version": "0.0.1"}))
        socket.receive_text()
        pushed = {"ltoken_v2": "invented-pushed-token", "ltuid_v2": "100000055", "uids": {"zzz": ZZZ_UID}}
        socket.send_text(WireProtocol.Encode(WireProtocol.ACCOUNTS, {"accounts": [pushed]}))
        deadline = time.monotonic() + 5
        while not any(account["ltuid_v2"] == "100000055" for account in AccountStore(dataDir).Load()):
            assert time.monotonic() < deadline, "the pushed account never arrived"
            time.sleep(0.02)
    stored = AccountStore(dataDir).Load()
    assert [account["_owner"] for account in stored if account["ltuid_v2"] == "100000055"] == [FAKE_CLIENT_ID]
    [listed] = api.get("/api/clients").json()["clients"]
    assert listed["accountGames"] == ["zzz"]
    api.post("/api/refresh")
    shown = [api.get(path).text for path in ("/api/clients", "/api/notes", "/api/hidden_lines")]
    files = [path.read_bytes() for path in dataDir.rglob("*") if path.is_file()]
    assert not any("invented-pushed-token" in text for text in shown)
    assert not any(b"invented-pushed-token" in data for data in files)


def test_NewAccountsFromAnAgentAreFetchedWithoutARefresh(api):
    assert api.get("/api/notes").json()["cards"] == []
    with api.websocket_connect("/ws/agent", headers=AUTH) as socket:
        socket.send_text(WireProtocol.Encode(WireProtocol.HELLO, {
            "protocol": WireProtocol.PROTOCOL_VERSION, "clientId": FAKE_CLIENT_ID, "name": "TEST-PC-01",
            "version": "0.0.1"}))
        socket.receive_text()
        pushed = {"ltoken_v2": "invented-pushed-token", "ltuid_v2": "100000055", "uids": {"zzz": ZZZ_UID}}
        socket.send_text(WireProtocol.Encode(WireProtocol.ACCOUNTS, {"accounts": [pushed]}))
        deadline = time.monotonic() + 5
        while api.get("/api/notes").json()["cards"] == []:
            assert time.monotonic() < deadline, "the new account's cards never showed"
            time.sleep(0.02)


# ---- routes ----

def test_TheStageModalPrefillReadsThePolledZzzNote(api):
    api.post("/api/refresh")
    assert api.post("/api/zzz/prefill", json={}).json() == {"available": True, "batteryCurrent": 100, "batteryMax": 240,
                                                  "dailiesDone": True, "stale": None}


def test_TheNotesPayloadHasOneCardPerShownAccountAndGame(api):
    assert api.post("/api/refresh").json() == {"ok": True, "cards": 3}
    notes = api.get("/api/notes").json()
    assert set(notes) == {"cards", "accounts", "updated", "age_seconds", "last_error"}
    assert [card["key"] for card in notes["cards"]] == [CardOf("genshin"), CardOf("zzz"), CardOf("hsr")]
    zzz = notes["cards"][1]
    assert (zzz["game"], zzz["label"], zzz["header"], zzz["error"]) == (
        "zzz", "Zenless Zone Zero", "Tester Lv50 - Europe Server", None)
    assert zzz["accountName"] == "Account 1"
    assert LTUID not in zzz["account"]
    assert zzz["lines"][0]["text"].startswith("Battery: 100/240 (11h 06m - ")
    assert zzz["lines"][0]["level"] == "done"
    assert notes["cards"][2] == {"key": CardOf("hsr"), "game": "hsr", "label": "Honkai: Star Rail",
                                 "account": zzz["account"], "accountName": "Account 1", "header": "",
                                 "error": "invented outage", "lines": []}
    assert (notes["accounts"], notes["last_error"]) == (1, None)


def test_HiddenLinesAreListedHiddenAndShownAgain(api, dataDir):
    api.post("/api/refresh")
    listed = api.get("/api/hidden_lines").json()
    assert listed["labels"]["zzz"] == ["Battery", "Dailies", "Periodic Conquest", "Ridu weekly", "Suibian Temple"]
    assert (listed["hidden"], listed["game_labels"]["zzz"]) == ({}, "Zenless Zone Zero")
    body = {"game": "zzz", "label": "Battery", "hidden": True}
    assert api.put("/api/hidden_lines", json=body).json() == {"ok": True, "hidden": {"zzz": ["Battery"]}}
    zzz = next(card for card in api.get("/api/notes").json()["cards"] if card["game"] == "zzz")
    assert [line["text"].split(":")[0] for line in zzz["lines"]] == ["Dailies"]
    assert ServerConfig.Load(dataDir).notesHidden == {"zzz": ["Battery"]}
    assert api.put("/api/hidden_lines", json=body | {"hidden": False}).json() == {"ok": True, "hidden": {}}


def test_AMutedGameDropsOutOfTheNotes(api, dataDir):
    assert api.get("/api/muted_games").json() == {"muted_games": []}
    assert api.put("/api/muted_games/hsr", json={"muted": True}).json() == {"ok": True, "muted_games": ["hsr"]}
    api.post("/api/refresh")
    assert [card["game"] for card in api.get("/api/notes").json()["cards"]] == ["genshin", "zzz"]
    assert ServerConfig.Load(dataDir).mutedGames == ["hsr"]
    assert api.put("/api/muted_games/hsr", json={"muted": False}).json()["muted_games"] == []


def test_ThePollIntervalHasAFloorAndTheColumnsAStep(api, dataDir):
    assert api.get("/api/poll_interval").json() == {"seconds": 300}
    assert api.put("/api/poll_interval", json={"seconds": 5}).json() == {"ok": True, "seconds": 30}
    assert api.get("/api/notes_columns").json() == {"columns": 2}
    assert api.put("/api/notes_columns", json={"columns": 3}).json() == {"columns": 3}
    assert api.put("/api/notes_columns", json={"columns": 4}).status_code == 422
    saved = json.loads((dataDir / "server.json").read_text(encoding="utf-8"))
    assert (saved["managerPollInterval"], saved["notesColumns"]) == (30, 3)


def test_TheNotesUseTheThresholdsRoutesOverrides(api):
    table = api.get("/api/thresholds").json()["thresholds"]
    table["zzz"]["battery"]["red_h"] = 12
    api.put("/api/thresholds", json={"thresholds": table})
    api.post("/api/refresh")
    zzz = next(card for card in api.get("/api/notes").json()["cards"] if card["game"] == "zzz")
    assert zzz["lines"][0]["level"] == "urgent"


def test_TheHoyolabExportIsTheRawEnvelope(api):
    export = api.get("/api/debug/hoyo_export").json()
    assert export[CardOf("zzz")]["retcode"] == 0
    assert export[CardOf("zzz")]["data"]["energy"]["restore"] == 40000
    assert export[CardOf("hsr")] == {"error": "invented outage"}


def test_DummyModeMarksRunOrders(api):
    assert api.get("/api/debug/dummy_mode").json() == {"enabled": False}
    assert api.put("/api/debug/dummy_mode", json={"enabled": True}).json() == {"enabled": True}
    with api.websocket_connect("/ws/agent", headers=AUTH) as socket:
        socket.send_text(WireProtocol.Encode(WireProtocol.HELLO, {
            "protocol": WireProtocol.PROTOCOL_VERSION, "clientId": FAKE_CLIENT_ID, "name": "TEST-PC-01",
            "version": "0.0.1"}))
        socket.receive_text()
        replies = []
        order = {"action": "run", "data": {"steps": [{"automaton": "Fake", "mode": "launch_menu"}]}, "timeout": 5}
        poster = threading.Thread(
            target=lambda: replies.append(api.post(f"/api/clients/{FAKE_CLIENT_ID}/command", json=order)))
        poster.start()
        command = WireProtocol.Decode(socket.receive_text())
        socket.send_text(WireProtocol.Encode(WireProtocol.COMMAND_RESULT, {"ok": True}, command.requestId))
        poster.join(5)
    assert command.data["dummy"] is True
    assert replies[0].status_code == 200


def test_TheBackupCarriesHiddenLinesCardsAndThePollInterval(api):
    api.put("/api/hidden_lines", json={"game": "zzz", "label": "Battery", "hidden": True})
    api.put("/api/note_cards", json={"key": CardOf("hsr"), "shown": False})
    api.put("/api/poll_interval", json={"seconds": 600})
    api.put("/api/notes_order", json={"keys": [CardOf("zzz"), CardOf("genshin")]})
    bundle = api.get(f"/api/backups/{api.post('/api/backups').json()['name']}").json()
    assert bundle["sections"]["notes"] == {"notesHidden": {"zzz": ["Battery"]}, "notesCards": {CardOf("hsr"): False},
                                           "notesNotify": {CardOf("hsr"): True},
                                           "notesOrder": [CardOf("zzz"), CardOf("genshin")]}
    assert bundle["sections"]["prefs"]["managerPollInterval"] == 600
    api.post("/api/backups/clear", json={"sections": ["notes", "prefs"]})
    assert api.get("/api/hidden_lines").json()["hidden"] == {}
    assert all(card["shown"] and card["notify"] for game in api.get("/api/note_cards").json()["games"] for card in game["cards"])
    assert api.get("/api/poll_interval").json() == {"seconds": 300}
    bad = {"kind": "automaton-manager-backup", "version": 2,
           "sections": {"notes": {"notesHidden": {"zzz": ["Battery"], "hsr": "Power"},
                                  "notesCards": {CardOf("hsr"): False, CardOf("zzz"): "no"},
                                  "notesNotify": {CardOf("hsr"): True, CardOf("zzz"): 1}},
                        "prefs": {"managerPollInterval": 5}}}
    result = api.post("/api/backups/restore", json={"bundle": bad, "sections": ["notes", "prefs"]}).json()
    assert result["counts"]["notes"] == {"set": 1, "cards": 1}
    assert "hidden note lines of 'hsr' skipped" in result["warnings"][0]
    assert f"note card '{CardOf('zzz')}' skipped" in result["warnings"][1]
    assert f"note card notification '{CardOf('zzz')}' skipped" in result["warnings"][2]
    assert api.get("/api/poll_interval").json() == {"seconds": 30}
    assert "accounts" not in json.dumps(bundle)

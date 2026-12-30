"""Per-account calendar state: moving older per-item state to the game's default account, reminder pushes per
account, and the calendar backup carrying the per-account state and the tracked accounts. Accounts are invented;
nothing reaches the network."""

from __future__ import annotations

import json

import pytest
from conftest import OFFLINE_SOURCES, LogIn, OfflineIcons, OfflinePages, OfflinePush
from FakeCalendarSources import DAY, HOUR, NOW, FakeSources
from FakeHoyolab import ACCOUNT, FakeHoyolab
from fastapi.testclient import TestClient

from automaton_manager.eventcalendar.accounts import CalendarAccounts
from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.items import ItemEdits
from automaton_manager.eventcalendar.items.ItemShape import AccountState
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.eventcalendar.timing.ReminderPush import TickAndPush
from automaton_manager.hoyolab.NoteCards import AccountId
from automaton_manager.server.App import CreateApp

MAIN = ACCOUNT | {"name": "Main"}
ALT = {"ltoken_v2": "invented-alt", "ltuid_v2": "100000077", "nicknames": {"zzz": "Proxy"},
       "uids": {"zzz": "1500000077"}, "enabled": ["zzz"]}
MAIN_ID = AccountId(MAIN)
ALT_ID = AccountId(ALT)
KEY = "zzz:aw:bounties:Invented"


class Accounts:
    """What the clients allow and the user tracks, changed by the tests between ticks."""

    def __init__(self) -> None:
        self.accounts: list[dict] = []
        self.notesCards = {"zzz:1500000077": True}
        self.choices: dict[str, list] = {}

    def Tracking(self) -> CalendarAccounts.AccountTracking:
        return CalendarAccounts.Track(self.accounts, self.choices, notesCards=self.notesCards)


class Pushes(list):
    def __call__(self, title: str, body: str, tag: str) -> int:
        self.append((title, body))
        return 1


@pytest.fixture(name="accounts")
def AccountsFixture() -> Accounts:
    return Accounts()


@pytest.fixture(name="service")
def ServiceFixture(dataDir, accounts) -> CalendarService:
    return CalendarService(dataDir, Games.DefaultGameSettings(), lambda: None, FakeSources().Sources(),
                           clock=lambda: NOW, tracking=accounts.Tracking)


def _WriteOldStore(dataDir, **state) -> None:
    item = {"key": KEY, "game": "zzz", "origin": "automatonworks", "category": "event", "name": "Invented bounty",
            "start_time": NOW - DAY, "end_time": NOW + DAY, **state}
    store = {"version": 2, "games": {"zzz": {"items": {KEY: item}}}}
    dataDir.mkdir(parents=True, exist_ok=True)
    (dataDir / "calendar_items.json").write_text(json.dumps(store), encoding="utf-8")


def _Stored(dataDir) -> dict:
    return json.loads((dataDir / "calendar_items.json").read_text(encoding="utf-8"))


def test_OlderStateMovesToTheGamesFirstAllowedAccount(service, accounts, dataDir):
    accounts.accounts = [MAIN, ALT]
    _WriteOldStore(dataDir, done=True, snoozed_until=NOW + HOUR)
    service.Payload()
    stored = _Stored(dataDir)
    item = stored["games"]["zzz"]["items"][KEY]
    assert stored["version"] == 3
    assert item["accounts"] == {MAIN_ID: {"done": True, "snoozed_until": NOW + HOUR}}
    assert "done" not in item


def test_OlderStateWithNoAccountWaitsForTheFirstOne(service, accounts, dataDir):
    _WriteOldStore(dataDir, done=True)
    [row] = service.Payload()["items"]["zzz"]
    assert (row["account"], row["done"]) == ("", True)
    accounts.accounts = [MAIN]
    [row] = service.Payload()["items"]["zzz"]
    assert (row["account"], row["done"]) == (MAIN_ID, True)
    assert set(_Stored(dataDir)["games"]["zzz"]["items"][KEY]["accounts"]) == {MAIN_ID}


def test_AnAccountThatStopsBeingTrackedKeepsItsState(service, accounts):
    accounts.accounts = [MAIN, ALT]
    accounts.choices = {"zzz": [MAIN_ID, ALT_ID]}
    key = _Remind(service, ALT_ID, NOW + DAY)
    accounts.choices = {"zzz": [MAIN_ID]}
    assert [row["account"] for row in service.Payload()["items"]["zzz"]] == [MAIN_ID]
    accounts.choices = {"zzz": [MAIN_ID, ALT_ID]}
    item = service.store.Load()["games"]["zzz"]["items"][key]
    assert AccountState(item, ALT_ID)["remind_at"] == NOW + DAY


def _Remind(service, account: str, remindAt: float) -> str:
    fields = {"name": "Invented rerun", "start_time": NOW + HOUR, "end_time": NOW + (2 * DAY),
              "accounts": {account: {"remind_at": remindAt}}}
    return service.Edit(lambda data: ItemEdits.CreateUserItem(data, "zzz", fields)[0])


def test_APushNamesTheAccountWhenTheGameTracksSeveral(service, accounts):
    accounts.accounts = [MAIN, ALT]
    accounts.choices = {"zzz": [MAIN_ID, ALT_ID]}
    key = _Remind(service, ALT_ID, NOW - 1)
    pushes = Pushes()
    assert TickAndPush(service, pushes) == [(key, ALT_ID)]
    assert pushes == [("Zenless Zone Zero event reminder (Proxy)", "Invented rerun")]


def test_APushForTheOnlyTrackedAccountHasThePlainTitle(service, accounts):
    accounts.accounts = [MAIN, ALT]
    _Remind(service, MAIN_ID, NOW - 1)
    pushes = Pushes()
    TickAndPush(service, pushes)
    assert pushes == [("Zenless Zone Zero event reminder", "Invented rerun")]


def test_HidingANoteCardSilencesItsExistingReminder(service, accounts):
    accounts.accounts = [MAIN, ALT]
    accounts.choices = {"zzz": [MAIN_ID, ALT_ID]}
    _Remind(service, ALT_ID, NOW - 1)
    _Remind(service, MAIN_ID, NOW - 1)
    accounts.notesCards = {}
    pushes = Pushes()
    TickAndPush(service, pushes)
    assert pushes == [("Zenless Zone Zero event reminder", "Invented rerun")]


def test_AReminderOfAnUntrackedAccountIsNotPushed(service, accounts):
    accounts.accounts = [MAIN, ALT]
    key = _Remind(service, ALT_ID, NOW - 1)
    pushes = Pushes()
    assert TickAndPush(service, pushes) == [(key, ALT_ID)]
    assert pushes == []


@pytest.fixture(name="api")
def ApiFixture(serverConfig, dataDir):
    serverConfig.notesCards = {"zzz:1500000077": True}
    app = CreateApp(serverConfig, dataDir, webDir=dataDir / "no-web", calendarSources=OFFLINE_SOURCES,
                    iconFetcher=OfflineIcons, pageFetcher=OfflinePages, pushPost=OfflinePush,
                    hoyolabApi=FakeHoyolab().Api(), pollNotes=False)
    with TestClient(app) as testClient:
        app.state.context.notes.accounts.MergeFromClient("client-a", [MAIN, ALT])
        yield LogIn(testClient)


def _Restore(api, bundle):
    return api.post("/api/backups/restore", json={"bundle": bundle, "sections": ["calendar"]})


def _SourceItem(api) -> None:
    context = api.app.state.context
    item = {"key": KEY, "game": "zzz", "origin": "automatonworks", "category": "event", "name": "Invented bounty",
            "start_time": NOW - DAY, "end_time": 4 * NOW}
    context.calendar.Edit(lambda data: data["games"].setdefault("zzz", {"items": {}})["items"].update({KEY: item}))


def test_TheCalendarBackupCarriesEachAccountsStateAndTheTrackedAccounts(api):
    _SourceItem(api)
    api.put("/api/calendar/accounts", json={"game": "zzz", "account": ALT_ID, "tracked": True})
    api.put("/api/calendar/tracking", json={"account": ALT_ID})
    api.post("/api/calendar/done", json={"key": KEY, "account": ALT_ID, "done": True})
    section = api.get(f"/api/backups/{api.post('/api/backups').json()['name']}").json()["sections"]["calendar"]
    assert (section["calendarAccounts"], section["calendarTracking"]) == ({"zzz": [MAIN_ID, ALT_ID]}, ALT_ID)
    [item] = section["items"]
    assert item["accounts"] == {ALT_ID: {**AccountState({}, ALT_ID), "done": True}}
    api.post("/api/calendar/done", json={"key": KEY, "account": ALT_ID, "done": False})
    api.put("/api/calendar/accounts", json={"game": "zzz", "account": ALT_ID, "tracked": False})
    bundle = {"kind": "automaton-manager-backup", "version": 2, "sections": {"calendar": section}}
    assert _Restore(api, bundle).status_code == 200
    rows = {row["account"]: row for row in api.get("/api/calendar").json()["items"]["zzz"]}
    assert (rows[MAIN_ID]["done"], rows[ALT_ID]["done"]) == (False, True)


def test_ABundleFromBeforeAccountsGivesItsStateToTheDefaultAccount(api):
    _SourceItem(api)
    item = {"key": KEY, "game": "zzz", "origin": "automatonworks", "category": "event", "name": "Invented bounty",
            "start_time": NOW - DAY, "end_time": 4 * NOW, "done": True}
    bundle = {"kind": "automaton-manager-backup", "version": 2, "sections": {"calendar": {"items": [item]}}}
    assert _Restore(api, bundle).json()["counts"]["calendar"]["set"] == 1
    [row] = api.get("/api/calendar").json()["items"]["zzz"]
    assert (row["account"], row["done"]) == (MAIN_ID, True)

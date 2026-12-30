"""Events & Reminders per HoYoLAB account: which accounts each game's card tracks (the first one a client allows until
the user picks), the Tracking filter, and the routes that refuse an account the game does not track. Accounts are
the invented ones of FakeHoyolab; the calendar sources are offline."""

from __future__ import annotations

import time

import pytest
from conftest import OFFLINE_SOURCES, LogIn, OfflineIcons, OfflinePages, OfflinePush
from FakeHoyolab import ACCOUNT, FakeHoyolab
from fastapi.testclient import TestClient

from automaton_manager.eventcalendar.items import ItemEdits
from automaton_manager.eventcalendar.timing import ReminderPush
from automaton_manager.hoyolab.NoteCards import AccountId
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig

HOUR = 3600
DAY = 86400
MAIN = ACCOUNT | {"name": "Main"}
ALT = {"ltoken_v2": "invented-alt", "ltuid_v2": "100000077", "nicknames": {"zzz": "Proxy"},
       "uids": {"zzz": "1500000077", "genshin": "700000077"}, "enabled": ["zzz"]}
MAIN_ID = AccountId(MAIN)
ALT_ID = AccountId(ALT)


@pytest.fixture(name="api")
def ApiFixture(serverConfig, dataDir):
    serverConfig.notesCards = {"zzz:1500000077": True}
    serverConfig.notesNotify = {"zzz:1500000077": True}
    app = CreateApp(serverConfig, dataDir, webDir=dataDir / "no-web", calendarSources=OFFLINE_SOURCES,
                    iconFetcher=OfflineIcons, pageFetcher=OfflinePages, pushPost=OfflinePush,
                    hoyolabApi=FakeHoyolab().Api(), pollNotes=False)
    with TestClient(app) as testClient:
        app.state.context.notes.accounts.MergeFromClient("client-a", [MAIN, ALT])
        yield LogIn(testClient)


def _Track(api, game: str, account: str, tracked: bool = True):
    return api.put("/api/calendar/accounts", json={"game": game, "account": account, "tracked": tracked})


def _Chore(api, **changes) -> str:
    now = int(time.time())
    body = {"game": "zzz", "category": "reminder", "name": "Invented chore", "startTime": now - HOUR,
            "endTime": now + DAY, **changes}
    return api.post("/api/calendar/items", json=body).json()["key"]


def _RowsByAccount(api, game: str = "zzz") -> dict[str, dict[str, dict]]:
    rows: dict[str, dict[str, dict]] = {}
    for row in api.get("/api/calendar").json()["items"][game]:
        if not row["preview"]:
            rows.setdefault(row["account"], {})[row["fileKey"]] = row
    return rows


def _Accounts(api, game: str) -> list[dict]:
    return next(entry["accounts"] for entry in api.get("/api/calendar/accounts").json()["games"]
                if entry["key"] == game)


def test_HidingANoteCardRemovesCalendarAccessAndRestoringItKeepsProgress(api):
    _Track(api, "zzz", ALT_ID)
    key = _Chore(api)
    api.post("/api/calendar/done", json={"key": key, "account": ALT_ID, "done": True})
    card = {"key": "zzz:1500000077", "shown": False}
    assert api.put("/api/note_cards", json=card).status_code == 200
    assert [row["id"] for row in _Accounts(api, "zzz")] == [MAIN_ID]
    assert ALT_ID not in _RowsByAccount(api)
    assert _Track(api, "zzz", ALT_ID).status_code == 404
    _Track(api, "zzz", MAIN_ID, tracked=False)
    assert api.put("/api/note_cards", json={**card, "shown": True}).status_code == 200
    assert _RowsByAccount(api)[ALT_ID][key]["done"]


def test_NoVisibleCardsDoesNotCreateAnAnonymousAccount(api):
    for account in (MAIN, ALT):
        card = {"key": f"zzz:{account['uids']['zzz']}", "shown": False}
        assert api.put("/api/note_cards", json=card).status_code == 200
    assert _Accounts(api, "zzz") == []
    assert api.get("/api/calendar").json()["accounts"]["zzz"] == []
    assert [row["id"] for row in _Accounts(api, "genshin")] == [MAIN_ID]


def test_EachGameTracksItsFirstAllowedAccountUntilTheUserPicks(api):
    zzz = _Accounts(api, "zzz")
    assert [(row["name"], row["nickname"], row["tracked"]) for row in zzz] == [("Main", None, True),
                                                                               ("Proxy", "Proxy", False)]
    # ALT allows only ZZZ: Genshin offers Main alone
    assert [row["id"] for row in _Accounts(api, "genshin")] == [MAIN_ID]
    assert api.get("/api/calendar").json()["accounts"]["zzz"] == [{"id": MAIN_ID, "name": "Main", "nickname": ""}]


def test_AccountsCountAsSeveralOnlyWhenAGameHasTwo(api):
    # MAIN and ALT both play ZZZ
    assert api.get("/api/calendar").json()["multiAccount"] is True
    # three games, one account each: in practice one account
    mainGenshinHsr = MAIN | {"uids": {"genshin": MAIN["uids"]["genshin"], "hsr": MAIN["uids"]["hsr"]}}
    api.app.state.context.notes.accounts.MergeFromClient("client-a", [mainGenshinHsr, ALT])
    assert api.get("/api/calendar").json()["multiAccount"] is False


def test_TurningASecondAccountOnKeepsTheFirstAndAddsItsSection(api, serverConfig):
    key = _Chore(api)
    assert _Track(api, "zzz", ALT_ID).status_code == 200
    assert serverConfig.calendarAccounts == {"zzz": [MAIN_ID, ALT_ID]}
    assert [account["id"] for account in api.get("/api/calendar").json()["accounts"]["zzz"]] == [MAIN_ID, ALT_ID]
    rows = _RowsByAccount(api)
    assert (key in rows[MAIN_ID]) and (key in rows[ALT_ID])
    assert ServerConfig.Load(api.app.state.context.dataDir).calendarAccounts == {"zzz": [MAIN_ID, ALT_ID]}


def test_NoTrackedAccountLeavesTheCardWithNoRows(api):
    _Chore(api)
    _Track(api, "zzz", MAIN_ID, tracked=False)
    body = api.get("/api/calendar").json()
    assert (body["accounts"]["zzz"], body["items"]["zzz"]) == ([], [])


def test_AnAccountNoClientAllowsForTheGameIs404(api):
    assert _Track(api, "genshin", ALT_ID).status_code == 404
    assert _Track(api, "zzz", "nobody").status_code == 404


def test_TheOpenCountIsWhatTheAccountsSectionShows(api):
    key = _Chore(api)
    _Track(api, "zzz", ALT_ID)
    api.post("/api/calendar/done", json={"key": key, "account": MAIN_ID, "done": True})
    assert [(row["id"], row["open"]) for row in _Accounts(api, "zzz")] == [(MAIN_ID, 0), (ALT_ID, 1)]


def test_StateRoutesRefuseAnAccountTheGameDoesNotTrack(api):
    key = _Chore(api)
    refused = {"key": key, "account": ALT_ID}
    assert api.post("/api/calendar/done", json={**refused, "done": True}).status_code == 400
    assert api.post("/api/calendar/snooze", json={**refused, "until": None}).status_code == 400
    assert api.put("/api/calendar/reminder", json={**refused, "days": 1}).status_code == 400
    assert api.request("DELETE", "/api/calendar/items", json=refused).status_code == 400
    assert api.post("/api/calendar/items", json={"game": "zzz", "name": "x", "startTime": 1, "endTime": 2,
                                                 "forAccount": ALT_ID}).status_code == 400


def test_EachAccountTicksOffAndSnoozesOnItsOwn(api):
    key = _Chore(api)
    _Track(api, "zzz", ALT_ID)
    until = int(time.time()) + HOUR
    api.post("/api/calendar/done", json={"key": key, "account": MAIN_ID, "done": True})
    api.post("/api/calendar/snooze", json={"key": key, "account": ALT_ID, "until": until})
    api.put("/api/calendar/reminder", json={"key": key, "account": ALT_ID, "days": 2})
    rows = _RowsByAccount(api)
    main, alt = rows[MAIN_ID][key], rows[ALT_ID][key]
    assert (main["done"], main["snoozed"], main["remindAt"]) == (True, False, None)
    assert (alt["done"], alt["snoozedUntil"]) == (False, until)
    assert alt["remindAt"] > time.time()


def test_AUserItemTiedToOneAccountShowsOnlyInItsSection(api):
    _Track(api, "zzz", ALT_ID)
    mine = _Chore(api, forAccount=ALT_ID)
    shared = _Chore(api)
    rows = _RowsByAccount(api)
    assert set(rows[ALT_ID]) == {mine, shared}
    assert set(rows[MAIN_ID]) == {shared}
    assert rows[ALT_ID][mine]["forAccount"] == ALT_ID


def test_TheTrackingFilterIsSavedAndFallsBackWhenItsAccountStopsBeingTracked(api, serverConfig):
    _Track(api, "zzz", ALT_ID)
    assert api.put("/api/calendar/tracking", json={"account": ALT_ID}).json() == {"tracking": ALT_ID}
    assert serverConfig.calendarTracking == ALT_ID
    assert api.get("/api/calendar").json()["tracking"] == ALT_ID
    _Track(api, "zzz", ALT_ID, tracked=False)
    assert api.get("/api/calendar").json()["tracking"] == ""
    assert api.get("/api/calendar/accounts").json()["tracking"] == ""


def test_AccountFilterKeepsMultipleSelectionsAndAllowsNone(api):
    _Track(api, "zzz", ALT_ID)
    for selection in (f"{MAIN_ID},{ALT_ID}", "-", ""):
        assert api.put("/api/calendar/tracking", json={"account": selection}).status_code == 200
        assert api.get("/api/calendar").json()["tracking"] == selection
    assert api.put("/api/calendar/tracking", json={"account": f"{MAIN_ID},unknown"}).status_code == 404


def test_TheTrackingFilterRefusesAnAccountNoGameTracks(api):
    assert api.put("/api/calendar/tracking", json={"account": ALT_ID}).status_code == 404
    assert api.put("/api/calendar/tracking", json={"account": ""}).json() == {"tracking": ""}


def test_ManagesOrderSortsTheListAndTheSectionsButNotWhichIsTrackedByDefault(api, serverConfig):
    assert _Track(api, "zzz", ALT_ID).status_code == 200
    reordered = api.put("/api/calendar/accounts/order", json={"game": "zzz", "accounts": [ALT_ID, MAIN_ID]})
    assert [row["id"] for row in next(game for game in reordered.json()["games"] if game["key"] == "zzz")["accounts"]] \
        == [ALT_ID, MAIN_ID]
    assert [account["id"] for account in api.get("/api/calendar").json()["accounts"]["zzz"]] == [ALT_ID, MAIN_ID]
    assert serverConfig.calendarAccountOrder == {"zzz": [ALT_ID, MAIN_ID]}
    # with no stored choice a game tracks its first account in login order, whatever the display order
    serverConfig.calendarAccounts = {}
    assert [account["id"] for account in api.get("/api/calendar").json()["accounts"]["zzz"]] == [MAIN_ID]


@pytest.mark.parametrize("accounts", [[MAIN_ID], [MAIN_ID, MAIN_ID], [MAIN_ID, "someone-else"]])
def test_AnOrderThatIsNotEachAccountOnceIsRefused(api, accounts):
    response = api.put("/api/calendar/accounts/order", json={"game": "zzz", "accounts": accounts})
    assert response.status_code == 422


def test_TheOrderTravelsInTheBackup(api, serverConfig):
    api.put("/api/calendar/accounts/order", json={"game": "zzz", "accounts": [ALT_ID, MAIN_ID]})
    name = api.post("/api/backups").json()["name"]
    bundle = api.get(f"/api/backups/{name}").json()
    assert bundle["sections"]["calendar"]["calendarAccountOrder"] == {"zzz": [ALT_ID, MAIN_ID]}
    serverConfig.calendarAccountOrder = {}
    api.post("/api/backups/restore", json={"bundle": bundle, "sections": ["calendar"]})
    assert serverConfig.calendarAccountOrder == {"zzz": [ALT_ID, MAIN_ID]}


def _DueReminderTitles(api, account: str, key: str) -> list[str]:
    """The titles pushed once this account's reminder on the item comes due."""
    calendar = api.app.state.context.calendar
    now = int(time.time())
    calendar.Edit(lambda data: ItemEdits.SetReminder(data, key, account, 1, now - (2 * DAY)))
    titles: list[str] = []

    def Notify(title: str, _body: str, tag: str) -> int:
        titles.append(title)
        return 1

    ReminderPush.TickAndPush(calendar, Notify)
    return titles


def _SetCard(api, uid: str, **choice: bool) -> None:
    assert api.put("/api/note_cards", json={"key": f"zzz:{uid}", **choice}).status_code == 200


def test_AnAccountWithNotifyOffGetsNoReminderPush(api):
    _Track(api, "zzz", ALT_ID)
    key = _Chore(api)
    assert _DueReminderTitles(api, ALT_ID, key) == ["Zenless Zone Zero event reminder (Proxy)"]
    _SetCard(api, "1500000077", notify=False)
    assert _DueReminderTitles(api, ALT_ID, key) == []


def test_AHiddenAccountsRemindersFollowItsNotifyChoice(api):
    _Track(api, "zzz", ALT_ID)
    key = _Chore(api)
    _SetCard(api, "1500000077", shown=False, notify=True)
    assert _DueReminderTitles(api, ALT_ID, key) == ["Zenless Zone Zero event reminder (Proxy)"]
    _SetCard(api, "1500000077", notify=False)
    assert _DueReminderTitles(api, ALT_ID, key) == []


def test_AnAccountManageStoppedTrackingGetsNoReminderPush(api):
    _Track(api, "zzz", ALT_ID)
    key = _Chore(api)
    _Track(api, "zzz", ALT_ID, tracked=False)
    assert _DueReminderTitles(api, ALT_ID, key) == []
    _SetCard(api, "1500000077", shown=False, notify=True)
    assert _DueReminderTitles(api, ALT_ID, key) == []

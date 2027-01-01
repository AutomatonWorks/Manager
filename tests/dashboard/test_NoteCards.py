"""Note cards per HoYoLAB account: one card per (account, game) pair a client allows, which of them show and which
notify (two server choices, Manage > Games & accounts), and that one with both off is not fetched. HoYoLAB is the invented one in
FakeHoyolab."""

from __future__ import annotations

import pytest
from conftest import OFFLINE_SOURCES, LogIn, OfflineIcons, OfflinePages, OfflinePush
from FakeHoyolab import ACCOUNT, LTUID, ZZZ_UID, CardOf, FakeHoyolab, ZzzNote
from fastapi.testclient import TestClient

from automaton_manager.hoyolab.NotesService import NotesService
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig

ALT_ZZZ_UID = "1500000077"
ALT_GENSHIN_UID = "700000077"
MAIN = ACCOUNT | {"name": "Main"}
ALT = {"ltoken_v2": "invented-alt-token", "ltuid_v2": "100000077", "nicknames": {"zzz": "Proxy"},
       "uids": {"zzz": ALT_ZZZ_UID, "genshin": ALT_GENSHIN_UID}, "enabled": ["zzz"]}
ALT_ZZZ = f"zzz:{ALT_ZZZ_UID}"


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
    return FakeHoyolab(notes={"zzz": ZzzNote()}, cards={"zzz": {"nickname": "Zelda", "level": 42}})


@pytest.fixture(name="pushes")
def PushesFixture() -> Pushes:
    return Pushes()


@pytest.fixture(name="service")
def ServiceFixture(dataDir, hoyolab, pushes) -> NotesService:
    config = ServerConfig()
    for game in ("genshin", "hsr"):
        config.games[game]["enabled"] = False
    notes = NotesService(dataDir, config, hoyolab.Api(), pushes.Notify, pushes.Close)
    notes.accounts.MergeFromClient("client-a", [MAIN, ALT])
    return notes


@pytest.fixture(name="api")
def ApiFixture(serverConfig, dataDir, hoyolab):
    app = CreateApp(serverConfig, dataDir, webDir=dataDir / "no-web", calendarSources=OFFLINE_SOURCES,
                    iconFetcher=OfflineIcons, pageFetcher=OfflinePages, pushPost=OfflinePush,
                    hoyolabApi=hoyolab.Api(), pollNotes=False)
    with TestClient(app) as testClient:
        app.state.context.notes.accounts.MergeFromClient("client-a", [MAIN, ALT])
        yield LogIn(testClient)


def _RequestedUids(hoyolab: FakeHoyolab) -> set[str]:
    return {params["role_id"] for _url, params, *_rest in hoyolab.calls if "role_id" in params}


def test_ASecondAccountsCardStartsHiddenAndIsNotFetched(service, hoyolab):
    result = service.RefreshOnce()
    assert set(result["notes"]) == {CardOf("zzz")}
    assert ALT_ZZZ_UID not in _RequestedUids(hoyolab)


def test_ShowingTheSecondAccountFetchesItsOwnCard(service, hoyolab):
    service.config.notesCards = {ALT_ZZZ: True}
    result = service.RefreshOnce()
    assert set(result["notes"]) == {CardOf("zzz"), ALT_ZZZ}
    assert {ZZZ_UID, ALT_ZZZ_UID} <= _RequestedUids(hoyolab)


def test_HidingTheFirstAccountsCardLeavesOnlyTheChosenOne(service):
    service.config.notesCards = {CardOf("zzz"): False, ALT_ZZZ: True}
    assert set(service.RefreshOnce()["notes"]) == {ALT_ZZZ}


def test_TwoCardsOfAGameNameTheAccountInTheirPushes(service, hoyolab, pushes):
    service.config.notesCards = {ALT_ZZZ: True}
    service.RefreshOnce()
    hoyolab.notes["zzz"] = ZzzNote(restore=3600)
    service.RefreshOnce()
    assert len({tag for title, body, tag in pushes}) == 2
    assert sorted(title for title, _body, tag in pushes) == ["Zenless Zone Zero (Main) notice",
                                                        "Zenless Zone Zero (Proxy) notice"]


def test_AHiddenCardSendsNoAlerts(service, hoyolab, pushes):
    service.config.notesCards = {CardOf("zzz"): False}
    service.RefreshOnce()
    hoyolab.notes["zzz"] = ZzzNote(restore=0, current=240)
    service.RefreshOnce()
    assert pushes == []


def test_TheCardsRouteListsEveryAllowedPairAndSavesAChoice(api, dataDir):
    [zzz] = [game for game in api.get("/api/note_cards").json()["games"] if game["key"] == "zzz"]
    assert [(card["key"], card["accountName"], card["nickname"], card["shown"]) for card in zzz["cards"]] == [
        (CardOf("zzz"), "Main", None, True), (ALT_ZZZ, "Proxy", "Proxy", False)]
    assert all(LTUID not in str(card) for card in zzz["cards"])
    # a game the client did not enable for the second account is not offered
    genshin = [game for game in api.get("/api/note_cards").json()["games"] if game["key"] == "genshin"]
    assert [card["accountName"] for card in genshin[0]["cards"]] == ["Main"]

    assert api.put("/api/note_cards", json={"key": ALT_ZZZ, "shown": True}).json() == {
        "ok": True, "cards": {ALT_ZZZ: True}, "notify": {ALT_ZZZ: False}}
    assert ServerConfig.Load(dataDir).notesCards == {ALT_ZZZ: True}
    assert api.put("/api/note_cards", json={"key": f"genshin:{ALT_GENSHIN_UID}", "shown": True}).status_code == 404


def test_TheCardsRouteShowsTheLevelOnceFetched(api):
    api.put("/api/note_cards", json={"key": ALT_ZZZ, "shown": True})
    api.post("/api/refresh")
    [zzz] = [game for game in api.get("/api/note_cards").json()["games"] if game["key"] == "zzz"]
    assert [(card["nickname"], card["level"]) for card in zzz["cards"]] == [("Zelda", 42), ("Proxy", 42)]
    cards = [card for card in api.get("/api/notes").json()["cards"] if card["game"] == "zzz"]
    assert [card["accountName"] for card in cards] == ["Main", "Proxy"]
    assert cards[0]["account"] != cards[1]["account"]


def test_AnAccountWithoutNameOrNicknameIsNumbered(api):
    api.app.state.context.notes.accounts.MergeFromClient("client-a", [MAIN, ALT | {"nicknames": {}}])
    [zzz] = [game for game in api.get("/api/note_cards").json()["games"] if game["key"] == "zzz"]
    assert [card["accountName"] for card in zzz["cards"]] == ["Main", "Account 2"]


def test_TheDraggedOrderSortsTheCardsAndUnlistedOnesGoLast(api, dataDir):
    api.put("/api/note_cards", json={"key": ALT_ZZZ, "shown": True})
    api.post("/api/refresh")
    keys = [card["key"] for card in api.get("/api/notes").json()["cards"]]
    assert keys.index(CardOf("zzz")) < keys.index(ALT_ZZZ)
    dragged = [ALT_ZZZ, CardOf("zzz")]
    assert api.put("/api/notes_order", json={"keys": [*dragged, ALT_ZZZ]}).json() == {"ok": True, "order": dragged}
    reordered = [card["key"] for card in api.get("/api/notes").json()["cards"]]
    assert reordered == dragged + [key for key in keys if key not in dragged]
    assert ServerConfig.Load(dataDir).notesOrder == dragged


def test_TheCardsListFollowsTheNotesOrderHiddenCardsIncluded(api):
    def ZzzKeys(body):
        return [card["key"] for game in body["games"] if game["key"] == "zzz" for card in game["cards"]]

    before = api.get("/api/note_cards").json()
    assert ZzzKeys(before) == [CardOf("zzz"), ALT_ZZZ]
    assert set(before["order"]) >= {CardOf("zzz"), ALT_ZZZ}
    # the second account's card is hidden, and the arrows still move it
    order = [ALT_ZZZ, *[key for key in before["order"] if key != ALT_ZZZ]]
    api.put("/api/notes_order", json={"keys": order})
    after = api.get("/api/note_cards").json()
    assert ZzzKeys(after) == [ALT_ZZZ, CardOf("zzz")]
    assert after["order"] == order


def test_ACardWithNotifyOffIsFetchedAndSendsNoAlerts(service, hoyolab, pushes):
    service.config.notesNotify = {CardOf("zzz"): False}
    service.RefreshOnce()
    hoyolab.notes["zzz"] = ZzzNote(restore=3600)
    assert set(service.RefreshOnce()["notes"]) == {CardOf("zzz")}
    assert pushes == []


def test_AHiddenCardThatNotifiesSendsAlertsAndStaysOffTheDashboard(service, hoyolab, pushes):
    service.config.notesCards = {CardOf("zzz"): False}
    service.config.notesNotify = {CardOf("zzz"): True}
    service.RefreshOnce()
    hoyolab.notes["zzz"] = ZzzNote(restore=3600)
    service.RefreshOnce()
    assert [title for title, _body, tag in pushes] == ["Zenless Zone Zero notice"]
    snapshot, _updated, _error = service.Snapshot()
    assert (snapshot["pairs"], snapshot["cards"], snapshot["notes"]) == ({}, {}, {})


def test_ShowAndNotifyAreSavedApart(api, dataDir):
    def Choices() -> dict[str, tuple[bool, bool]]:
        return {card["key"]: (card["shown"], card["notify"]) for game in api.get("/api/note_cards").json()["games"]
                for card in game["cards"]}

    main = CardOf("zzz")
    assert (Choices()[main], Choices()[ALT_ZZZ]) == ((True, True), (False, False))
    # hiding a card leaves its notifications on, and showing one leaves them off
    api.put("/api/note_cards", json={"key": main, "shown": False})
    api.put("/api/note_cards", json={"key": ALT_ZZZ, "shown": True})
    assert (Choices()[main], Choices()[ALT_ZZZ]) == ((False, True), (True, False))
    api.put("/api/note_cards", json={"key": ALT_ZZZ, "notify": True})
    assert Choices()[ALT_ZZZ] == (True, True)
    assert ServerConfig.Load(dataDir).notesNotify == {main: True, ALT_ZZZ: True}


def test_AGameThatOnlyNotifiesHasNoCardButKeepsItsTrackersListed(api):
    api.put("/api/note_cards", json={"key": CardOf("zzz"), "shown": False, "notify": True})
    api.post("/api/refresh")
    assert "zzz" not in {card["game"] for card in api.get("/api/notes").json()["cards"]}
    assert "zzz" in api.get("/api/hidden_lines").json()["labels"]
    assert api.post("/api/zzz/prefill", json={}).json() == {"available": False}
    # an account asked for by its UID is read from its polled note, shown or not
    assert api.post("/api/zzz/prefill", json={"uid": CardOf("zzz").split(":")[1]}).json()["available"] is True

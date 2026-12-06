"""A HoYoLAB account a client adds, through the agent socket, starts on everywhere the dashboard can switch it off: its
note cards show, Events & Reminders tracks it and its games are switched on in Settings > Games. That holds for an
account deleted and added back after being switched off, and for a game turned on in the client for an account it
already had. Accounts are invented (FakeHoyolab)."""

from __future__ import annotations

import time

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_TOKEN, OFFLINE_SOURCES, LogIn, OfflineIcons, OfflinePages, OfflinePush
from FakeHoyolab import ACCOUNT, ZZZ_UID, FakeHoyolab
from fastapi.testclient import TestClient

from automaton_manager.hoyolab.NoteCards import AccountId
from automaton_manager.server.App import CreateApp
from automaton_manager.shared import WireProtocol

AUTH = {"Authorization": f"Bearer {FAKE_TOKEN}"}
SECOND_ZZZ_UID = "1500000088"
SECOND = {"ltoken_v2": "invented-second-token", "ltuid_v2": "100000088", "uids": {"zzz": SECOND_ZZZ_UID},
          "enabled": ["zzz"]}
MAIN_ZZZ = f"zzz:{ZZZ_UID}"
SECOND_ZZZ = f"zzz:{SECOND_ZZZ_UID}"
WAIT_SECONDS = 5


@pytest.fixture(name="api")
def ApiFixture(serverConfig, dataDir):
    app = CreateApp(serverConfig, dataDir, webDir=dataDir / "no-web", calendarSources=OFFLINE_SOURCES,
                    iconFetcher=OfflineIcons, pageFetcher=OfflinePages, pushPost=OfflinePush,
                    hoyolabApi=FakeHoyolab().Api(), pollNotes=False)
    with TestClient(app) as testClient:
        yield LogIn(testClient)


def _Push(api, accounts: list[dict], until, saved: bool = False) -> None:
    """What the Windows client sends when its accounts change, then waits for until() to hold."""
    with api.websocket_connect("/ws/agent", headers=AUTH) as socket:
        socket.send_text(WireProtocol.Encode(WireProtocol.HELLO, {
            "protocol": WireProtocol.PROTOCOL_VERSION, "clientId": FAKE_CLIENT_ID, "name": "TEST-PC-01",
            "version": "0.0.1"}))
        socket.receive_text()
        socket.send_text(WireProtocol.Encode(WireProtocol.ACCOUNTS, {"accounts": accounts, "saved": saved}))
        deadline = time.monotonic() + WAIT_SECONDS
        while not until():
            assert time.monotonic() < deadline, "the pushed accounts never took effect"
            time.sleep(0.02)


def _Shown(api) -> dict[str, bool]:
    return {card["key"]: card["shown"] for game in api.get("/api/note_cards").json()["games"]
            for card in game["cards"]}


def _Tracked(api, game: str) -> list[str]:
    entries = [entry for entry in api.get("/api/calendar/accounts").json()["games"] if entry["key"] == game]
    return [account["id"] for entry in entries for account in entry["accounts"] if account["tracked"]]


def _Enabled(api) -> dict[str, bool]:
    return {game["key"]: game["enabled"] for game in api.get("/api/calendar/games").json()["games"]}


def _SetEnabled(api, **enabled: bool) -> None:
    current = api.get("/api/calendar/games").json()["games"]
    api.put("/api/calendar/games", json={"games": [{"key": game["key"], "enabled": enabled.get(game["key"],
                                                                                              game["enabled"])}
                                                   for game in current]})


def test_ASecondAccountIsShownAndTrackedWhenAdded(api):
    _Push(api, [ACCOUNT], until=lambda: MAIN_ZZZ in _Shown(api))
    _Push(api, [ACCOUNT, SECOND], until=lambda: _Shown(api).get(SECOND_ZZZ) is True)
    assert _Shown(api)[MAIN_ZZZ]
    assert sorted(_Tracked(api, "zzz")) == sorted([AccountId(ACCOUNT), AccountId(SECOND)])


def test_AnAccountSwitchedOffDeletedAndAddedAgainComesBackOn(api):
    _Push(api, [ACCOUNT, SECOND], until=lambda: _Shown(api).get(SECOND_ZZZ) is True)
    api.put("/api/note_cards", json={"key": SECOND_ZZZ, "shown": False})
    api.put("/api/calendar/accounts", json={"game": "zzz", "account": AccountId(SECOND), "tracked": False})
    _Push(api, [ACCOUNT], saved=True, until=lambda: SECOND_ZZZ not in _Shown(api))
    _Push(api, [ACCOUNT, SECOND], until=lambda: _Shown(api).get(SECOND_ZZZ) is True)
    assert AccountId(SECOND) in _Tracked(api, "zzz")


def test_AGameSwitchedOffInTheWebIsSwitchedOnByANewAccount(api):
    _SetEnabled(api, zzz=False, hsr=False)
    _Push(api, [SECOND], until=lambda: _Enabled(api)["zzz"])
    # SECOND has no HSR, so HSR stays off
    assert _Enabled(api) == {"zzz": True, "genshin": True, "hsr": False}


def test_AGameTurnedOnInTheClientCountsAsNew(api):
    _Push(api, [ACCOUNT | {"enabled": ["zzz"]}], until=lambda: MAIN_ZZZ in _Shown(api))
    _SetEnabled(api, genshin=False)
    _Push(api, [ACCOUNT | {"enabled": ["zzz", "genshin"]}], until=lambda: _Enabled(api)["genshin"])
    assert all(_Shown(api).values())


def test_ChoicesForAccountsAlreadyThereAreKept(api):
    _Push(api, [ACCOUNT, SECOND], until=lambda: _Shown(api).get(SECOND_ZZZ) is True)
    api.put("/api/note_cards", json={"key": SECOND_ZZZ, "shown": False})
    api.put("/api/calendar/accounts", json={"game": "zzz", "account": AccountId(SECOND), "tracked": False})
    _SetEnabled(api, hsr=False)
    renamed = SECOND | {"name": "Renamed"}
    _Push(api, [ACCOUNT, renamed], until=lambda: any(card["accountName"] == "Renamed"
                                                     for game in api.get("/api/note_cards").json()["games"]
                                                     for card in game["cards"]))
    assert _Shown(api)[SECOND_ZZZ] is False
    assert _Tracked(api, "zzz") == [AccountId(ACCOUNT)]
    assert _Enabled(api)["hsr"] is False

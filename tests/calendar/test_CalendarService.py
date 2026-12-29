"""The calendar service with injected sources: refresh scheduling and locking, the region shift at ingest, Ennead
winning a matched pair, reminders and the store file. Ported from Ultra's refresh-lock, reminder and store tests."""

import threading

import pytest
from FakeCalendarSources import DAY, HOUR, NOW, AwDocument, EnneadPayload, FakeSources
from FakeHoyolab import ACCOUNT

from automaton_manager.eventcalendar.accounts.CalendarAccounts import Track
from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.CalendarStore import StoreUnreadable
from automaton_manager.eventcalendar.items import ItemEdits
from automaton_manager.eventcalendar.items.ItemShape import AccountState
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.eventcalendar.sources.CalendarRefresh import DEFAULT_POLL_HOURS, RETRY_SECONDS

ENNEAD_KEY = "zzz:events:101:Test Festival"
AW_KEY = "zzz:aw:events:test-festival"
BOUNTY_KEY = "zzz:aw:bounties:DataBounty"


@pytest.fixture(name="fakes")
def FakesFixture():
    return FakeSources(ennead={"zzz": EnneadPayload()}, automatonWorks={"zzz": AwDocument()})


@pytest.fixture(name="service")
def ServiceFixture(dataDir, fakes):
    saved = []
    calendar = CalendarService(dataDir, Games.DefaultGameSettings(), lambda: saved.append(True), fakes.Sources(),
                               clock=lambda: NOW)
    calendar.saved = saved
    return calendar


def _Items(service, game="zzz"):
    return service.store.Load()["games"][game]["items"]


def _LockFreeFromAnotherThread(lock) -> bool:
    """The lock is reentrant, so it has to be probed from another thread."""
    result = []

    def Probe():
        acquired = lock.acquire(timeout=0.5)
        result.append(acquired)
        if acquired:
            lock.release()

    thread = threading.Thread(target=Probe)
    thread.start()
    thread.join()
    return result[0]


def test_FetchesRunWithoutTheStoreLock(service, fakes):
    seen = []
    fakes.onFetch = lambda: seen.append(_LockFreeFromAnotherThread(service.store.lock))
    service.Refresh()
    assert seen
    assert all(seen)


def test_EnneadServerTimesMoveFromItsAccountsServerAndApiTimesDoNot(service):
    service.Refresh()
    items = _Items(service)
    # Ennead's account is on Asia (its challenge resets at 04:00 UTC+8); the player is on Europe
    asiaToEurope = 7 * HOUR
    assert items["zzz:challenges:7:Trial Tower"]["start_time"] == NOW - (5 * DAY) + (8 * HOUR) + asiaToEurope
    assert items["zzz:challenges:7:Trial Tower"]["server_fields"] == ["start_time", "end_time"]
    # "2026-11-20T04:00" Europe is 03:00 UTC
    assert items[BOUNTY_KEY]["start_time"] == 1_795_143_600
    assert items[BOUNTY_KEY]["multiplier"] == 2


def test_EnneadTimesAtTheUpdateAreTheSameInstantOnEveryServer(service, fakes):
    patchStart = NOW - (2 * DAY)
    # stores the API's patch notice first, the boundary Ennead's times are compared with
    service.Refresh()
    fakes.ennead["zzz"] = EnneadPayload(events=[
        {"id": 102, "name": "Grand Defense", "type_name": "ActivityTypeOther",
         "start_time": patchStart + HOUR, "end_time": NOW + (40 * DAY) + HOUR}])
    service.Refresh(force=True)
    item = _Items(service)["zzz:events:102:Grand Defense"]
    assert (item["start_time"], item["end_time"]) == (patchStart, NOW + (40 * DAY))
    assert item["server_fields"] == []


def test_EnneadWinsAMatchedPairAndTheTwinIsHidden(service, fakes):
    # the API's festival only comes in before Ennead lists it
    fakes.ennead["zzz"] = EnneadPayload(events=[])
    service.Refresh()
    assert _Items(service)[AW_KEY]["superseded_by"] is None
    fakes.ennead["zzz"] = EnneadPayload()
    service.Refresh(force=True)
    assert _Items(service)[AW_KEY]["superseded_by"] == ENNEAD_KEY
    rows = {row["key"] for row in service.Payload()["items"]["zzz"]}
    assert (ENNEAD_KEY in rows) and (AW_KEY not in rows) and (BOUNTY_KEY in rows)


def test_AFailedFetchRetriesInTenMinutes(service, fakes):
    fakes.ennead = {}
    service.Refresh()
    entry = service.store.Load()["games"]["zzz"]
    assert entry["fetched"] == NOW - (DEFAULT_POLL_HOURS * HOUR) + RETRY_SECONDS
    fakes.calls.clear()
    service.Refresh(now=NOW + RETRY_SECONDS)
    assert ("ennead", "zzz") in fakes.calls


def test_AFreshCacheSkipsTheNetworkUnlessForced(service, fakes):
    service.Refresh()
    fakes.calls.clear()
    service.Refresh(now=NOW + 10)
    assert fakes.calls == []
    service.Refresh(force=True, now=NOW + 20)
    assert len(fakes.calls) == 6


def test_TheRefreshIntervalIsReadOnEveryRefresh(dataDir, fakes):
    pollHours = [DEFAULT_POLL_HOURS]
    service = CalendarService(dataDir, Games.DefaultGameSettings(), lambda: None, fakes.Sources(),
                              clock=lambda: NOW, pollHours=lambda: pollHours[0])
    service.Refresh()
    fakes.calls.clear()
    service.Refresh(now=NOW + (2 * HOUR))
    # genshin and hsr have no fake data, so they are retried either way
    assert ("ennead", "zzz") not in fakes.calls
    pollHours[0] = 1
    service.Refresh(now=NOW + (2 * HOUR))
    assert ("ennead", "zzz") in fakes.calls


def test_AnUnknownSchemaIsRefusedAndNotRetriedAtOnce(service, fakes):
    fakes.automatonWorks["zzz"] = AwDocument(schema=3)
    service.Refresh()
    entry = service.store.Load()["games"]["zzz"]
    assert "unknown schema" in entry["aw_document"]["error"]
    assert BOUNTY_KEY not in entry["items"]


def test_ChangingTheRegionMovesStoredItemsOnce(service):
    service.Refresh()
    before = _Items(service)
    service.SetRegion("zzz", "asia")
    after = _Items(service)
    assert service.saved == [True]
    assert after[ENNEAD_KEY]["start_time"] == before[ENNEAD_KEY]["start_time"] - (7 * HOUR)
    assert after[BOUNTY_KEY]["start_time"] == before[BOUNTY_KEY]["start_time"] - (7 * HOUR)
    assert after["zzz:aw:patch:9.9"]["end_time"] == before["zzz:aw:patch:9.9"]["end_time"]
    service.Refresh(force=True)
    assert _Items(service)[ENNEAD_KEY]["start_time"] == after[ENNEAD_KEY]["start_time"]


def test_TheRegionFollowsTheTrackedAccountsServer(service):
    # Asia UIDs: digit 8 for Genshin, "17" (Singapore, TW/HK/MO) for ZZZ
    account = ACCOUNT | {"uids": {"genshin": "800000001", "zzz": "1700000003"}}
    service.Tracking = lambda: Track([account], {})
    service.Refresh()
    regions = {game: service.gameSettings[game]["region"] for game in Games.GAME_KEYS}
    assert regions == {"genshin": "asia", "zzz": "tw_hk_mo", "hsr": "europe"}
    saves = len(service.saved)
    service.Refresh(force=True)
    assert len(service.saved) == saves


def _Reminded(service, remindAt, **state):
    def Create(data):
        key, _ = ItemEdits.CreateUserItem(data, "zzz", {"name": "Invented reminder", "start_time": NOW - HOUR,
                                                        "end_time": NOW + (2 * DAY),
                                                        "accounts": {"": {"remind_at": remindAt, **state}}})
        return key
    return service.Edit(Create)


def _State(service, key):
    return AccountState(_Items(service)[key], "")


def test_ADueReminderStaysDueUntilCleared(service):
    key = _Reminded(service, NOW - 1)
    assert service.Tick() == [(key, "")]
    [row] = [row for row in service.Payload()["items"]["zzz"] if row["key"] == key]
    assert (row["reminder_due"], row["remind_at"]) == (True, None)
    service.Edit(lambda data: ItemEdits.SetReminder(data, key, "", None, NOW))
    assert _State(service, key)["reminder_due_at"] is None


def test_AReminderDueWhileSnoozedIsDropped(service):
    key = _Reminded(service, NOW - 1, snoozed_until=NOW + DAY)
    assert service.Tick() == []
    state = _State(service, key)
    assert (state["remind_at"], state["reminder_due_at"]) == (None, None)


def test_AFutureReminderWaits(service):
    key = _Reminded(service, NOW + HOUR)
    assert service.Tick() == []
    assert _State(service, key)["remind_at"] == NOW + HOUR


def test_TheTickPrunes(service):
    service.Edit(lambda data: ItemEdits.CreateUserItem(data, "zzz", {"name": "Old", "start_time": NOW - (200 * DAY),
                                                                     "end_time": NOW - (100 * DAY)}, "zzz:old"))
    service.Tick()
    assert "zzz:old" not in _Items(service)


def test_AnUnreadableStoreIsNeverSavedOver(service):
    service.store.path.parent.mkdir(parents=True, exist_ok=True)
    service.store.path.write_text("{ truncated", encoding="utf-8")
    with pytest.raises(StoreUnreadable):
        service.Tick()
    assert service.store.path.read_text(encoding="utf-8") == "{ truncated"


def test_AStoreThatIsNotUtf8IsUnreadable(service):
    service.store.path.parent.mkdir(parents=True, exist_ok=True)
    service.store.path.write_bytes(b'{"games": "\xff"}')
    with pytest.raises(StoreUnreadable):
        service.store.Load()


def test_AMissingStoreIsAFreshInstall(service):
    assert service.store.Load()["games"] == {}


def test_ThePayloadOrdersGamesAndCarriesBannerThresholds(service, fakes):
    fakes.ennead["zzz"] = EnneadPayload(banners=[
        {"state": "GACHA_STATE_IN_PROGRESS", "banner_type": "GACHA_TYPE_CHARACTER_UP", "version": "9.9",
         "start_time": NOW - DAY, "end_time": NOW + DAY, "agents": [{"name": "Invented Agent", "rarity": "S"}]}])
    service.Refresh()
    payload = service.Payload()
    assert [game["key"] for game in payload["games"]] == ["genshin", "zzz", "hsr"]
    assert payload["games"][1]["reset_utc_offset_hours"] == 1
    assert payload["games"][1]["challenge_cadence_days"] == {"ChallengeTypeChasm": 42}
    assert (payload["banners"]["zzz"]["red_h"], payload["banners"]["genshin"]) == (24, None)

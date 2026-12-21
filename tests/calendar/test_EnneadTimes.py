"""Placing Ennead's times on the player's server, with the challenge starts and patch boundaries Ennead and the
AutomatonWorks API gave on 2026-12-06."""

from datetime import datetime, timedelta, timezone

from automaton_manager.eventcalendar.items.ItemShape import ORIGIN_ENNEAD, NewItem
from automaton_manager.eventcalendar.items.Merge import ApplyRegion
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.eventcalendar.timing import EnneadTimes

HOUR = 3600
UTC8 = timezone(timedelta(hours=8))


def _At(wallUtc8: str) -> int:
    return int(datetime.strptime(wallUtc8, "%Y-%m-%d %H:%M").replace(tzinfo=UTC8).timestamp())


def _Challenges(*starts: str) -> list[dict]:
    return [{"start_time": _At(start)} for start in starts]


# Star Rail's version 4.7 and Genshin's 7.2, as the API's patch notices store them
HSR_PATCH = (_At("2026-11-11 06:00"), _At("2026-12-23 06:00"))
GI_PATCH = (_At("2026-11-04 06:00"), _At("2026-12-16 06:00"))


def test_TheAccountsServerIsWhereMostChallengesStartAt0400():
    # Star Rail's account: 11:00 UTC+8 is 04:00 on Europe; "Hidden Stage" opens with the update instead
    hsr = _Challenges("2026-11-30 11:00", "2026-11-16 11:00", "2026-11-11 07:00", "2026-11-02 11:00")
    assert EnneadTimes.AccountOffsetHours(hsr) == 1
    # Zenless Zone Zero's: Annihilation Simulacrum follows the version, the rest reset on Asia
    zzz = _Challenges("2026-12-02 04:00", "2026-11-27 04:00", "2026-10-21 06:00")
    assert EnneadTimes.AccountOffsetHours(zzz) == 8
    assert EnneadTimes.AccountOffsetHours([]) == EnneadTimes.DEFAULT_ACCOUNT_OFFSET


def test_UpdateTimesSnapToThePatchAndServerTimesKeepTheirWallClock():
    europe = 1
    grandDefense = {"start_time": _At("2026-11-04 07:00"), "end_time": _At("2026-12-16 07:00")}
    assert EnneadTimes.PlaceTimes(grandDefense, list(GI_PATCH), 8, europe) == []
    assert (grandDefense["start_time"], grandDefense["end_time"]) == GI_PATCH
    # Star Rail's Gala ends with the version, two hours before the next maintenance: the same instant everywhere
    gala = {"start_time": _At("2026-11-11 07:00"), "end_time": _At("2026-12-23 03:59")}
    assert EnneadTimes.PlaceTimes(gala, list(HSR_PATCH), 1, europe) == []
    assert gala["end_time"] == _At("2026-12-23 03:59")
    # Frames of Fierce Splendor: 10:00 on Ennead's Asia account is 10:00 on Europe too
    frames = {"start_time": _At("2026-11-27 10:00"), "end_time": _At("2026-12-07 03:59")}
    assert EnneadTimes.PlaceTimes(frames, list(GI_PATCH), 8, europe) == ["start_time", "end_time"]
    assert frames["start_time"] == _At("2026-11-27 10:00") + (7 * HOUR)


def _HsrStore(apiShift: int, start: int, end: int) -> dict:
    item = NewItem(key="hsr:events:1:Planar Fissure", game="hsr", origin=ORIGIN_ENNEAD, category="event",
                   name="Planar Fissure", start_time=start + apiShift, end_time=end + apiShift)
    item["upstream"] = {"start_time": start + apiShift, "end_time": end + apiShift}
    patch = NewItem(key="hsr:aw:patch:4.7", game="hsr", origin="automatonworks", category="notice",
                    start_time=HSR_PATCH[0], end_time=HSR_PATCH[1])
    challenges = _Challenges("2026-11-30 11:00", "2026-11-16 11:00", "2026-11-02 11:00")
    return {"version": 3, "games": {"hsr": {"api_shift": apiShift, "challenges": challenges,
                                            "items": {item["key"]: item, patch["key"]: patch}}}}


def test_ItemsStoredWithTheOldAsiaShiftArePlacedAgainOnce():
    # stored for Europe as if Ennead's Star Rail account were on Asia: seven hours late
    start, end = _At("2026-11-23 11:00"), _At("2026-12-07 10:59")
    store = _HsrStore(7 * HOUR, start, end)
    settings = Games.DefaultGameSettings()
    assert ApplyRegion(store, "hsr", settings)
    item = store["games"]["hsr"]["items"]["hsr:events:1:Planar Fissure"]
    # Ennead's account is on Europe, like the player: 04:00 server time stays where it is
    assert (item["start_time"], item["end_time"]) == (start, end)
    assert item["upstream"]["start_time"] == start
    assert item["server_fields"] == ["start_time", "end_time"]
    assert store["games"]["hsr"]["api_shift"] == 0
    assert not ApplyRegion(store, "hsr", settings)

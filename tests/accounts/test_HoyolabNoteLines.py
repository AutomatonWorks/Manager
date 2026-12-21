"""The note lines: texts, traffic-light levels against the thresholds, countdowns that stay right however old the
cache is, the server a UID plays on, and the Parametric Transformer anchor. Every time is pinned; the data is invented.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from FakeHoyolab import GENSHIN_UID, HSR_UID, ZZZ_UID, GenshinNote, HsrNote, ZzzNote

from automaton_manager.alerts import Thresholds
from automaton_manager.eventcalendar.items.Levels import LEVEL_DONE, LEVEL_NORMAL, LEVEL_URGENT, LEVEL_WARN
from automaton_manager.hoyolab import GameServers, Transformer
from automaton_manager.hoyolab.NoteClock import CHECK, CROSS, FETCHED_AT_KEY
from automaton_manager.hoyolab.NoteLevels import EscalatedLines, LevelRose, LineLabel
from automaton_manager.hoyolab.NoteLines import LINE_LABELS, ConstellationEventLevel, FormatLines
from automaton_manager.hoyolab.NotesPayload import CardHeader

HOUR = 3600
DAY = 86400
EUROPE = timezone(timedelta(hours=1))
# Wednesday 2026-11-18 12:00 on the Europe server
NOW = datetime(2026, 11, 18, 12, tzinfo=EUROPE).timestamp()


def _Clock(seconds: float) -> str:
    """The server's local wall clock, with the weekday when it is not today (the test machine's timezone varies)."""
    done = datetime.fromtimestamp(NOW + seconds)
    if done.date() == datetime.fromtimestamp(NOW).date():
        return f"{done:%H:%M}"
    return f"{done:%a %H:%M}"


def _Line(lines: list, label: str) -> tuple[str, str]:
    return next(line for line in lines if line[0].startswith(label))


# ---- the server a UID plays on ----

@pytest.mark.parametrize(("game", "uid", "server"), [
    ("genshin", "600000000", "os_usa"), ("genshin", "700000000", "os_euro"), ("genshin", "1800000000", "os_asia"),
    ("hsr", "1700000000", "prod_official_eur"), ("zzz", "1000000000", "prod_gf_us"), ("zzz", "1500000000", "prod_gf_eu"),
])
def test_TheUidTellsTheServer(game, uid, server):
    assert GameServers.ServerFor(game, uid) == server
    assert GameServers.RegionProblem(game, uid) is None


@pytest.mark.parametrize(("game", "uid"), [("genshin", ""), ("genshin", None), ("genshin", "1234"),
                                           ("genshin", "400000000"), ("wuwa", "700000000")])
def test_AMalformedUidHasNoServer(game, uid):
    assert GameServers.ServerFor(game, uid) is None
    assert "unrecognized region" in GameServers.RegionProblem(game, uid)


@pytest.mark.parametrize(("game", "uid"), [("genshin", "100000000"), ("hsr", "500000000"), ("zzz", "10000000")])
def test_ChinaIsRefusedButKeepsItsResetOffset(game, uid):
    assert GameServers.RegionProblem(game, uid) == GameServers.REGION_NOT_SUPPORTED
    assert GameServers.ServerUtcOffset(game, uid) == 8


# ---- texts and levels ----

def test_TheBatteryLineShowsTheCountAndWhenItFills():
    lines = FormatLines("zzz", ZzzNote(restore=40000), ZZZ_UID, now=NOW)
    assert lines[0] == (f"Battery: 100/240 (11h 06m - {_Clock(40000)})", LEVEL_DONE)
    assert lines[1] == (f"Dailies: {CHECK}", LEVEL_DONE)


@pytest.mark.parametrize(("restore", "level"), [(0, LEVEL_URGENT), (HOUR, LEVEL_URGENT), (5 * HOUR, LEVEL_WARN),
                                                (7 * HOUR, LEVEL_DONE)])
def test_AResourceColoursByTheTimeLeftToFull(restore, level):
    assert FormatLines("zzz", ZzzNote(restore=restore), ZZZ_UID, now=NOW)[0][1] == level


def test_AFullResourceSaysFull():
    assert FormatLines("zzz", ZzzNote(restore=0, current=240), ZZZ_UID, now=NOW)[0][0] == "Battery: 240/240 (full)"


def test_TheUsersThresholdsDriveTheColour():
    table = Thresholds.Effective({"zzz": {"battery": {"red_h": 10}}})
    assert FormatLines("zzz", ZzzNote(restore=5 * HOUR), ZZZ_UID, table, now=NOW)[0][1] == LEVEL_URGENT


def test_ACountdownRunsOnFromTheMomentItWasFetched():
    note = ZzzNote(restore=40000) | {FETCHED_AT_KEY: NOW - HOUR}
    assert FormatLines("zzz", note, ZZZ_UID, now=NOW)[0][0] == f"Battery: 100/240 (10h 06m - {_Clock(40000 - HOUR)})"
    stale = ZzzNote(restore=HOUR) | {FETCHED_AT_KEY: NOW - (2 * HOUR)}
    assert FormatLines("zzz", stale, ZZZ_UID, now=NOW)[0] == ("Battery: 100/240 (full)", LEVEL_URGENT)


def test_AnUndoneDailyTurnsRedAsTheResetClosesIn():
    undone = ZzzNote(card_sign="CardSignNo")
    morning = datetime(2026, 11, 18, 1, tzinfo=EUROPE).timestamp()
    assert _Line(FormatLines("zzz", undone, ZZZ_UID, now=NOW), "Dailies") == (f"Dailies: {CROSS}", LEVEL_NORMAL)
    assert _Line(FormatLines("zzz", undone, ZZZ_UID, now=morning), "Dailies")[1] == LEVEL_URGENT


def test_TheWeeklyBossCountsAgainstTheUsersTarget():
    table = Thresholds.Effective({})
    table["genshin"]["weekly_boss"]["target"] = 2
    lines = FormatLines("genshin", GenshinNote(remain_resin_discount_num=1), GENSHIN_UID, table, now=NOW)
    assert _Line(lines, "Weekly boss") == ("Weekly boss discounts: 0 left", LEVEL_DONE)


def test_TheWeeklyBossTargetFollowsTheGamesOwnLimit():
    table = Thresholds.Effective({})
    table["genshin"]["weekly_boss"]["target"] = 2
    note = GenshinNote(remain_resin_discount_num=4, resin_discount_num_limit=5)
    lines = FormatLines("genshin", note, GENSHIN_UID, table, now=NOW)
    assert _Line(lines, "Weekly boss")[0] == "Weekly boss discounts: 1 left"


@pytest.mark.parametrize(("game", "note", "uid"), [
    ("genshin", GenshinNote(transformer={"obtained": True, "recovery_time": {"reached": True}},
                            week_active_progress={"unlock": True, "progress_current": 1, "progress_total": 5}),
     GENSHIN_UID),
    ("hsr", HsrNote(), HSR_UID),
    ("zzz", ZzzNote(bounty_commission={"unlock": True, "num": 1, "total": 4},
                    weekly_task={"unlock": True, "cur_point": 100, "max_point": 1300},
                    temple_running={"auto_work": {"is_auto_work_running": True, "auto_work_ended": False}}), ZZZ_UID),
])
def test_TheLineCatalogueListsEveryLineInOrder(game, note, uid):
    labels = [LineLabel(text) for text, _level in FormatLines(game, note, uid, now=NOW)]
    assert labels == LINE_LABELS[game]


@pytest.mark.parametrize(("autoWork", "expected"), [
    ({"is_auto_work_running": True, "auto_work_ended": False, "left_ts": 71857},
     (f"Suibian Temple: 19h 57m - {_Clock(71857)}", LEVEL_DONE)),
    ({"is_auto_work_running": True, "auto_work_ended": True, "left_ts": 0}, ("Suibian Temple: ready to claim", LEVEL_URGENT)),
    ({"is_auto_work_running": False, "auto_work_ended": False, "left_ts": 0}, ("Suibian Temple: not running", LEVEL_URGENT)),
])
def test_TheTempleShowsWhenItsAutoWorkEnds(autoWork, expected):
    lines = FormatLines("zzz", ZzzNote(temple_running={"auto_work": autoWork}), ZZZ_UID, now=NOW)
    assert _Line(lines, "Suibian Temple") == expected


def test_ATempleWithoutAutoWorkHasNoLine():
    lines = FormatLines("zzz", ZzzNote(temple_running={"auto_work": None, "level": 1}), ZZZ_UID, now=NOW)
    assert "Suibian Temple" not in [LineLabel(text) for text, _level in lines]


def test_ExpeditionsIdleOrUncollectedAreRed():
    idle = FormatLines("genshin", GenshinNote(), GENSHIN_UID, now=NOW)
    assert _Line(idle, "Expeditions") == ("Expeditions: none queued", LEVEL_URGENT)
    finished = GenshinNote(expeditions=[{"status": "Finished", "remained_time": 0}], current_expedition_num=1)
    done = FormatLines("genshin", finished, GENSHIN_UID, now=NOW)
    assert _Line(done, "Expeditions") == ("Expeditions: ready to collect", LEVEL_URGENT)


def test_HsrLinesAndTheReserve():
    lines = FormatLines("hsr", HsrNote(), HSR_UID, now=NOW)
    assert [text.split(":")[0] for text, _level in lines] == ["Power", "Reserve", "Dailies", "DU/CW", "Echo of War"]
    assert _Line(lines, "Reserve") == ("Reserve: 100/2400", LEVEL_NORMAL)
    done = FormatLines("hsr", HsrNote(period_score=18000, current_rogue_score=0), HSR_UID, now=NOW)
    assert _Line(done, "DU/CW") == ("DU/CW: 18000/18000", LEVEL_DONE)


# ---- the Parametric Transformer ----

def _Transformer(**recovery) -> dict:
    return {"obtained": True, "recovery_time": {"Day": 0, "Hour": 0, "Minute": 0, "Second": 0, "reached": False,
                                                **recovery}}


def test_ACoarseTransformerShowsNoClock():
    line = _Line(FormatLines("genshin", GenshinNote(transformer=_Transformer(Day=5)), GENSHIN_UID, now=NOW),
                 "Parametric")
    assert line[0] == "Parametric Transformer: ~5d"


def test_AnAnchoredTransformerEarnsAClock():
    note = GenshinNote(transformer=_Transformer(Day=1), **{Transformer.DEADLINE_KEY: NOW + DAY + HOUR})
    line = _Line(FormatLines("genshin", note, GENSHIN_UID, now=NOW), "Parametric")
    assert line[0] == f"Parametric Transformer: ~1d 1h - {datetime.fromtimestamp(NOW + DAY + HOUR):%a %H:%M}"


def test_AnAnchorPastDueSaysDue():
    note = GenshinNote(transformer=_Transformer(Hour=1), **{Transformer.DEADLINE_KEY: NOW - 1})
    assert _Line(FormatLines("genshin", note, GENSHIN_UID, now=NOW), "Parametric") == \
        ("Parametric Transformer: ~due", LEVEL_URGENT)


def test_TheAnchorIsSetWhenTheTransformerIsUsed():
    anchors: dict = {}
    assert Transformer.Observe(anchors, GENSHIN_UID, {"obtained": True, "recovery_time": {"reached": True}},
                               now=NOW) is None
    deadline = Transformer.Observe(anchors, GENSHIN_UID, _Transformer(Day=6), now=NOW + 300)
    assert deadline == NOW + 300 + Transformer.COOLDOWN_SECONDS


def test_ADownwardTickPinsTheDeadline():
    anchors: dict = {}
    Transformer.Observe(anchors, GENSHIN_UID, _Transformer(Hour=5), now=NOW)
    assert Transformer.Observe(anchors, GENSHIN_UID, _Transformer(Hour=4), now=NOW + 300) == NOW + 300 + (5 * HOUR)


def test_AnAnchorTheApiContradictsIsDropped():
    anchors = {GENSHIN_UID: {"reached": False, "anchor": NOW, "deadline": NOW + (3 * DAY), "last_api": DAY,
                             "last_seen": NOW - DAY}}
    assert Transformer.Observe(anchors, GENSHIN_UID, _Transformer(Day=1), now=NOW) is None


# ---- the comment event, the week and escalation ----

@pytest.mark.parametrize(("when", "done", "level"), [
    (datetime(2026, 11, 16, 2, tzinfo=timezone(timedelta(hours=8))), 0, LEVEL_URGENT),
    (datetime(2026, 11, 16, 5, tzinfo=timezone(timedelta(hours=8))), 0, LEVEL_DONE),
    (datetime(2026, 11, 22, 12, tzinfo=timezone(timedelta(hours=8))), 4, LEVEL_WARN),
    (datetime(2026, 11, 22, 12, tzinfo=timezone(timedelta(hours=8))), 5, LEVEL_DONE),
])
def test_TheConstellationEventKeepsPaceWithTheGameWeek(when, done, level):
    assert ConstellationEventLevel(done, 5, 8, when.timestamp()) == level


def test_OnlyARiseIsAnEscalation():
    assert LevelRose(LEVEL_NORMAL, LEVEL_WARN) and LevelRose(LEVEL_WARN, LEVEL_URGENT)
    assert not LevelRose(LEVEL_URGENT, LEVEL_WARN)
    assert not LevelRose(LEVEL_WARN, LEVEL_DONE)
    assert EscalatedLines({"Battery": LEVEL_WARN}, [("Battery: 1", LEVEL_URGENT), ("Dailies: x", LEVEL_DONE)]) == \
        [("Battery: 1", LEVEL_URGENT)]


def test_TheCardHeaderAlwaysEndsInServer():
    assert CardHeader({"nickname": "Tester", "level": 60, "region_name": "Europe"}) == "Tester Lv60 - Europe Server"
    assert CardHeader({"nickname": "Tester", "level": 60, "region_name": "Europe Server"}) == \
        "Tester Lv60 - Europe Server"
    assert CardHeader({}) == ""

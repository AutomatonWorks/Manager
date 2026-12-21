"""Folding source batches into the store, pruning, the upstream snapshot and revert, and the region shift: ported from
Ultra's recurring-done, multiplier and prune tests plus the new revert (#8) and region rules."""

import pytest

from automaton_manager.eventcalendar.items import ItemEdits
from automaton_manager.eventcalendar.items.ItemShape import (
    ORIGIN_AUTOMATONWORKS,
    ORIGIN_ENNEAD,
    PRUNE_AFTER_DAYS,
    STATE_DEFAULTS,
    NewItem,
    PruneExpired,
)
from automaton_manager.eventcalendar.items.Merge import ApplyRegion, UpsertFromSource
from automaton_manager.eventcalendar.sources import Games

DAY = 86400
HOUR = 3600
NOW = 1000 * DAY
KEY = "zzz:challenges:42:Invented Assault"
BOUNTY = "zzz:aw:bounties:DataBounty"


def _Empty():
    return {"version": 3, "games": {}}


def _Fresh(start, end, name="Invented Assault", key=KEY, **extra):
    return [{"key": key, "category": "challenge", "name": name, "start_time": start, "end_time": end, **extra}]


def _Item(data, key=KEY):
    return data["games"]["zzz"]["items"][key]


def _SeedDone(data, start, end, now):
    """The item done by two accounts; returns their states."""
    UpsertFromSource(data, "zzz", _Fresh(start, end), ORIGIN_ENNEAD, now)
    item = _Item(data)
    item["accounts"] = {account: {"done": True, "done_occurrence": start, "done_count": 2, "done_week": start}
                        for account in ("a1", "a2")}
    return item["accounts"]["a1"], item["accounts"]["a2"]


def test_ANewCycleClearsDone():
    data = _Empty()
    first, second = _SeedDone(data, NOW - (7 * DAY), NOW - DAY, NOW)
    UpsertFromSource(data, "zzz", _Fresh(NOW + DAY, NOW + (7 * DAY)), ORIGIN_ENNEAD, NOW)
    for state in (first, second):
        assert (state["done"], state["done_occurrence"], state["done_count"], state["done_week"]) == (False, None, 0,
                                                                                                      None)
    assert _Item(data)["start_time"] == NOW + DAY


def test_ACorrectionToTheSameWindowKeepsDone():
    data = _Empty()
    first, _second = _SeedDone(data, NOW - (7 * DAY), NOW - DAY, NOW)
    UpsertFromSource(data, "zzz", _Fresh(NOW - (7 * DAY), NOW - (2 * DAY), "Invented Assault II"), ORIGIN_ENNEAD, NOW)
    assert (first["done"], _Item(data)["name"]) == (True, "Invented Assault II")


@pytest.mark.parametrize("origin", [ORIGIN_ENNEAD, ORIGIN_AUTOMATONWORKS])
def test_NoSourceCorrectsALiveItem(origin):
    data = _Empty()
    UpsertFromSource(data, "zzz", _Fresh(NOW - DAY, NOW + DAY), origin, NOW)
    UpsertFromSource(data, "zzz", _Fresh(NOW + (5 * DAY), NOW + (9 * DAY)), origin, NOW)
    assert _Item(data)["start_time"] == NOW - DAY


def test_ALiveItemTakesATimeTheSourceNowPinsButKeepsTheRest():
    data = _Empty()
    shift = 7 * HOUR
    serverTimes = _Fresh(NOW - DAY + shift, NOW + DAY + shift, server_fields=["start_time", "end_time"])
    UpsertFromSource(data, "zzz", serverTimes, ORIGIN_ENNEAD, NOW)
    pinnedEnd = _Fresh(NOW - (3 * DAY), NOW + DAY, server_fields=["start_time"])
    UpsertFromSource(data, "zzz", pinnedEnd, ORIGIN_ENNEAD, NOW)
    item = _Item(data)
    assert (item["start_time"], item["end_time"], item["server_fields"]) == (NOW - DAY + shift, NOW + DAY,
                                                                              ["start_time"])


def test_AUserEditIsNeverTouchedButItsUpstreamIsRefreshed():
    data = _Empty()
    first, _second = _SeedDone(data, NOW - (7 * DAY), NOW - DAY, NOW)
    ItemEdits.UpdateItem(data, KEY, {"name": "My name"})
    UpsertFromSource(data, "zzz", _Fresh(NOW + DAY, NOW + (7 * DAY)), ORIGIN_ENNEAD, NOW)
    item = _Item(data)
    assert (first["done"], item["start_time"], item["name"]) == (True, NOW - (7 * DAY), "My name")
    assert item["upstream"]["start_time"] == NOW + DAY
    assert ItemEdits.EditedFields(item) == ["name", "start_time", "end_time"]


def test_UndatedAndAlreadyPrunableItemsAreSkipped():
    data = _Empty()
    UpsertFromSource(data, "zzz", _Fresh(None, None) + _Fresh(NOW - (120 * DAY), NOW - (100 * DAY), key="zzz:old")
                     + _Fresh(NOW - (10 * DAY), NOW - (5 * DAY), key="zzz:recent"), ORIGIN_ENNEAD, NOW)
    assert list(data["games"]["zzz"]["items"]) == ["zzz:recent"]


def test_ABountyMultiplierIsSeededAndFollowsTheNextPatch():
    data = _Empty()
    UpsertFromSource(data, "zzz", _Fresh(NOW - (9 * DAY), NOW - (5 * DAY), key=BOUNTY, multiplier=2),
                     ORIGIN_AUTOMATONWORKS, NOW)
    assert _Item(data, BOUNTY)["multiplier"] == 2
    assert not UpsertFromSource(data, "zzz", _Fresh(NOW - (9 * DAY), NOW - (5 * DAY), key=BOUNTY, multiplier=2),
                                ORIGIN_AUTOMATONWORKS, NOW)
    assert UpsertFromSource(data, "zzz", _Fresh(NOW + DAY, NOW + (5 * DAY), key=BOUNTY, multiplier=3),
                            ORIGIN_AUTOMATONWORKS, NOW)
    assert _Item(data, BOUNTY)["multiplier"] == 3


def test_RevertPutsBackTheSourcesValuesAndUnpins():
    data = _Empty()
    UpsertFromSource(data, "zzz", _Fresh(NOW - DAY, NOW + DAY), ORIGIN_ENNEAD, NOW)
    ItemEdits.UpdateItem(data, KEY, {"name": "Renamed", "end_time": NOW + (3 * DAY)})
    ItemEdits.RevertItem(data, KEY)
    item = _Item(data)
    assert (item["name"], item["end_time"], item["user_edited"]) == ("Invented Assault", NOW + DAY, False)
    assert ItemEdits.EditedFields(item) == []


def test_RevertIsRefusedForUserAndUneditedItems():
    data = _Empty()
    UpsertFromSource(data, "zzz", _Fresh(NOW - DAY, NOW + DAY), ORIGIN_ENNEAD, NOW)
    with pytest.raises(ItemEdits.ItemRefused):
        ItemEdits.RevertItem(data, KEY)
    key, _ = ItemEdits.CreateUserItem(data, "zzz", {"name": "Mine", "start_time": NOW, "end_time": NOW + DAY})
    with pytest.raises(ItemEdits.ItemRefused):
        ItemEdits.RevertItem(data, key)


def test_SavingWithoutChangesDoesNotPin():
    data = _Empty()
    UpsertFromSource(data, "zzz", _Fresh(NOW - DAY, NOW + DAY), ORIGIN_ENNEAD, NOW)
    item = _Item(data)
    assert not ItemEdits.UpdateItem(data, KEY, {"name": item["name"], "start_time": item["start_time"],
                                                "end_time": item["end_time"], "red_h": None, "icon": ""})
    assert not item["user_edited"]


def _Stored(**fields):
    """fields may mix the item's own with the state of its one account, "a1"."""
    state = {name: value for name, value in fields.items() if name in STATE_DEFAULTS}
    shared = {name: value for name, value in fields.items() if name not in STATE_DEFAULTS}
    item = NewItem(key="zzz:file:manual:User1", game="zzz", category="event", name="Event", accounts={"a1": state},
                   **shared)
    return {"games": {"zzz": {"items": {item["key"]: item}}}}


TRACKED = {"zzz": ["a1"]}


def _Count(data):
    return len(data["games"]["zzz"]["items"])


def test_ANotDoneItemIsPrunedAfterTwoPatches():
    kept = _Stored(origin=ORIGIN_ENNEAD, start_time=NOW - (90 * DAY), end_time=NOW - ((PRUNE_AFTER_DAYS - 1) * DAY))
    assert (PruneExpired(kept, NOW, TRACKED), _Count(kept)) == (False, 1)
    gone = _Stored(origin=ORIGIN_ENNEAD, start_time=NOW - (95 * DAY), end_time=NOW - ((PRUNE_AFTER_DAYS + 1) * DAY))
    assert (PruneExpired(gone, NOW, TRACKED), _Count(gone)) == (True, 0)


def test_ADoneUserItemGoesWhenItEndsButASourceItemWaits():
    assert PruneExpired(_Stored(done=True, start_time=NOW - DAY, end_time=NOW - 1), NOW, TRACKED)
    assert not PruneExpired(_Stored(done=True, start_time=NOW - DAY, end_time=NOW + DAY), NOW, TRACKED)
    assert not PruneExpired(_Stored(origin=ORIGIN_AUTOMATONWORKS, done=True, start_time=NOW - DAY,
                                    end_time=NOW - 1), NOW, TRACKED)


def test_AUserItemDoneByOnlyOneOfTwoAccountsStays():
    assert not PruneExpired(_Stored(done=True, start_time=NOW - DAY, end_time=NOW - 1), NOW, {"zzz": ["a1", "a2"]})


def test_RecurringSnoozedAndRemindedItemsAreNeverPruned():
    old = {"start_time": NOW - (200 * DAY), "end_time": NOW - (190 * DAY)}
    assert not PruneExpired(_Stored(repeat_days=7, **old), NOW, TRACKED)
    assert not PruneExpired(_Stored(repeat_monthly_day=3, **old), NOW, TRACKED)
    assert not PruneExpired(_Stored(snoozed_until=NOW + DAY, **old), NOW, TRACKED)
    assert not PruneExpired(_Stored(remind_at=NOW + DAY, **old), NOW, TRACKED)


def test_ARegionChangeMovesEnneadAndServerTimesButNotUtcOnes():
    settings = Games.DefaultGameSettings()
    data = _Empty()
    ApplyRegion(data, "zzz", settings)
    UpsertFromSource(data, "zzz", _Fresh(NOW - DAY, NOW + DAY, server_fields=["start_time", "end_time"]),
                     ORIGIN_ENNEAD, NOW)
    UpsertFromSource(data, "zzz", _Fresh(NOW, NOW + (2 * DAY), key=BOUNTY, server_fields=["end_time"]),
                     ORIGIN_AUTOMATONWORKS, NOW)
    data["games"]["zzz"]["aw_offset"] = 1
    ItemEdits.UpdateItem(data, KEY, {"name": "Pinned"})
    settings["zzz"]["region"] = "america"
    assert ApplyRegion(data, "zzz", settings)
    ennead, bounty = _Item(data), _Item(data, BOUNTY)
    # Europe (+1) to America (-5): six hours later in UTC, for live and edited items too
    assert (ennead["start_time"], ennead["upstream"]["end_time"]) == (NOW - DAY + (6 * HOUR), NOW + DAY + (6 * HOUR))
    assert (bounty["start_time"], bounty["end_time"]) == (NOW, NOW + (2 * DAY) + (6 * HOUR))
    assert not ApplyRegion(data, "zzz", settings)

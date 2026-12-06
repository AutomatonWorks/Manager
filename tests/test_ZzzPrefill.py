"""The stage modal's battery and "coffee already claimed", read from the notes the poller already holds."""

from FakeHoyolab import OneCardResult, ZzzNote

from automaton_manager.games.zzz.NotesPrefill import Prefill

NOW = 1_800_000_000.0


def test_WithoutAZzzNoteThereIsNothingToPrefill():
    assert Prefill({}) == {"available": False}
    assert Prefill(OneCardResult("genshin", {"data": {}})) == {"available": False}
    assert Prefill(OneCardResult("zzz", {"error": "invented outage"})) == {"available": False}


def test_ALiveNoteGivesTheBatteryAndTheDailies():
    body = Prefill(OneCardResult("zzz", {"data": ZzzNote(current=130)}), NOW)
    assert body == {"available": True, "batteryCurrent": 130, "batteryMax": 240, "dailiesDone": True, "stale": None}


def test_UnfinishedDailiesLeaveTheCoffeeToClaim():
    note = ZzzNote(vitality={"current": 100, "max": 400})
    assert Prefill(OneCardResult("zzz", {"data": note}), NOW)["dailiesDone"] is False


def test_ACachedNoteSaysWhenItWasFetched():
    body = Prefill(OneCardResult("zzz", {"data": ZzzNote(), "stale": NOW - 60}), NOW)
    assert body["available"] is True
    assert body["stale"]

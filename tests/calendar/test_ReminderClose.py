"""The push of a calendar reminder is taken back once the user deals with the reminder, and only then."""

from __future__ import annotations

import pytest
from FakeCalendarSources import DAY, HOUR, NOW, FakeSources

from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.items import ItemEdits
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.eventcalendar.timing.ReminderClose import CloseOutdated
from automaton_manager.eventcalendar.timing.ReminderPush import TickAndPush


def _Service(dataDir) -> CalendarService:
    return CalendarService(dataDir, Games.DefaultGameSettings(), lambda: None, FakeSources().Sources(),
                           clock=lambda: NOW)


@pytest.fixture(name="service")
def ServiceFixture(dataDir):
    return _Service(dataDir)


def _Pushed(service, delivered: int = 1, state: dict | None = None, **fields) -> str:
    item = {"name": "Invented rerun", "start_time": NOW - HOUR, "end_time": NOW + DAY,
            "accounts": {"": {"remind_at": NOW - 1, **(state or {})}}, **fields}
    key = service.Edit(lambda data: ItemEdits.CreateUserItem(data, "zzz", item)[0])
    TickAndPush(service, lambda title, body, tag: delivered)
    return key


def _Closed(service) -> list[str]:
    closed: list[str] = []
    CloseOutdated(service, closed.extend)
    return closed


DEALT_WITH = {
    "done": lambda data, key: ItemEdits.SetDone(data, key, "", True, NOW - HOUR, None),
    "snoozed": lambda data, key: ItemEdits.SetSnooze(data, key, "", NOW + HOUR),
    "cleared": lambda data, key: ItemEdits.SetReminder(data, key, "", None, NOW),
    "set again": lambda data, key: ItemEdits.SetReminder(data, key, "", 1, NOW),
    "deleted": lambda data, key: ItemEdits.DeleteItem(data, key, ""),
}


@pytest.mark.parametrize("change", DEALT_WITH.values(), ids=DEALT_WITH.keys())
def test_DealingWithAReminderClosesItsPushOnce(service, change):
    key = _Pushed(service)
    assert _Closed(service) == []
    service.Edit(lambda data: change(data, key))
    assert _Closed(service) == [f"event::{key}"]
    assert _Closed(service) == []


def test_APushSentBeforeARestartIsStillClosed(service, dataDir):
    key = _Pushed(service)
    service.Edit(lambda data: ItemEdits.SetSnooze(data, key, "", NOW + HOUR))
    assert _Closed(_Service(dataDir)) == [f"event::{key}"]


def test_TheDoneOfAnEarlierOccurrenceDoesNotClose(service):
    _Pushed(service, repeat_days=7, state={"done": True, "done_occurrence": NOW - HOUR - (7 * DAY)})
    assert _Closed(service) == []


def test_AReminderOnAnItemAlreadyDoneStays(service):
    _Pushed(service, state={"done": True})
    assert _Closed(service) == []


def test_APushNoBrowserTookIsNotClosed(service):
    key = _Pushed(service, delivered=0)
    service.Edit(lambda data: ItemEdits.SetSnooze(data, key, "", NOW + HOUR))
    assert _Closed(service) == []

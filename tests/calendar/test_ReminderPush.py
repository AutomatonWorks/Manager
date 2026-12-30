"""Calendar reminders as pushes: a reminder that comes due is pushed as "<Game> event reminder" with the item's name,
and one that reaches nobody is not lost: it is re-armed for the next tick until its event starts or, when it came due
on an event already running, until that occurrence ends. Ported from Ultra's reminder retry tests; the push is a
stand-in, nothing reaches the network."""

from __future__ import annotations

import pytest
from FakeCalendarSources import DAY, HOUR, NOW, FakeSources

from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.items import ItemEdits
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.eventcalendar.timing.ReminderPush import TickAndPush


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> float:
        return self.now


class FakeNotify:
    """Answers each push with how many browsers took it, or raises; records what was pushed."""

    def __init__(self, delivered: int = 0, error: Exception | None = None) -> None:
        self.delivered = delivered
        self.error = error
        self.pushed: list[tuple[str, str, str]] = []

    def __call__(self, title: str, body: str, tag: str) -> int:
        self.pushed.append((title, body, tag))
        if self.error is not None:
            raise self.error
        return self.delivered


@pytest.fixture(name="clock")
def ClockFixture():
    return Clock()


@pytest.fixture(name="service")
def ServiceFixture(dataDir, clock):
    return CalendarService(dataDir, Games.DefaultGameSettings(), lambda: None, FakeSources().Sources(), clock=clock)


def _Put(service, startsInHours: float, endsInHours: float) -> str:
    fields = {"name": "Invented rerun", "start_time": NOW + (startsInHours * HOUR),
              "end_time": NOW + (endsInHours * HOUR), "accounts": {"": {"remind_at": NOW - 1}}}
    return service.Edit(lambda data: ItemEdits.CreateUserItem(data, "zzz", fields)[0])


def _Item(service, key: str) -> dict:
    """The anonymous account's state on the item: these tests have no HoYoLAB account."""
    return service.store.Load()["games"]["zzz"]["items"][key]["accounts"][""]


def test_ADueReminderIsPushedWithTheGameAndName(service):
    key = _Put(service, 5, 48)
    notify = FakeNotify(delivered=1)
    assert TickAndPush(service, notify) == [(key, "")]
    assert notify.pushed == [("Zenless Zone Zero event reminder", "Invented rerun", f"event::{key}")]
    assert _Item(service, key)["remind_at"] is None


def test_AFailedPushBeforeTheEventStartsIsRetriedNextTick(service, clock):
    key = _Put(service, 5, 48)
    TickAndPush(service, FakeNotify(0))
    assert _Item(service, key)["remind_at"] == NOW
    clock.now = NOW + 60
    notify = FakeNotify(delivered=1)
    assert TickAndPush(service, notify) == [(key, "")]
    assert len(notify.pushed) == 1
    # still shown as due since the first time it came due
    assert _Item(service, key)["reminder_due_at"] == NOW - 1


def test_AFailedPushOnARunningEventIsRetriedUntilItEnds(service, clock):
    key = _Put(service, -10, 1)
    TickAndPush(service, FakeNotify(0))
    assert _Item(service, key)["remind_at"] == NOW
    clock.now = NOW + (2 * HOUR)
    TickAndPush(service, FakeNotify(0))
    assert _Item(service, key)["remind_at"] is None


def test_AFailedPushAfterTheEventEndedIsDropped(service):
    key = _Put(service, -48, -1)
    TickAndPush(service, FakeNotify(0))
    assert _Item(service, key)["remind_at"] is None


def test_APushThatRaisesIsRetried(service):
    key = _Put(service, 5, 48)
    TickAndPush(service, FakeNotify(error=OSError("network down")))
    assert _Item(service, key)["remind_at"] == NOW


def test_AReminderClearedByTheUserIsNotRetried(service, clock):
    key = _Put(service, 5, 48)

    def ClearThenFail(title: str, body: str, tag: str) -> int:
        service.Edit(lambda data: ItemEdits.SetReminder(data, key, "", None, clock.now))
        return 0

    TickAndPush(service, ClearThenFail)
    assert _Item(service, key)["remind_at"] is None


def test_ANewReminderSetMeanwhileIsKept(service, clock):
    key = _Put(service, 5, 48)
    later = NOW + DAY

    def SetNewThenFail(title: str, body: str, tag: str) -> int:
        service.Edit(lambda data: ItemEdits.SetReminder(data, key, "", 1, clock.now))
        return 0

    TickAndPush(service, SetNewThenFail)
    assert _Item(service, key)["remind_at"] == later

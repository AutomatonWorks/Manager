"""Stored schedules (Ultra's tests/test_schedule_validation.py, test_scheduler_tick.py, test_schedule_macros.py): the
routes, what the scheduler fires and when, and the schedules' backup section. Invented ids and times only."""

import asyncio
from datetime import datetime

import pytest
from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME

from automaton_manager.schedules import Scheduler, ScheduleStore

OTHER_CLIENT = "fedcba9876543210fedcba9876543210"
RUN = {"automaton": "Test-Automaton", "mode": "dailies", "onFinish": "none"}


@pytest.fixture
def seeded(client):
    registry = client.app.state.context.registry
    registry.Disconnect(registry.Connect(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "1.0"))
    return client


def _Add(seeded, **fields):
    return seeded.post("/api/schedules", json={"clientId": FAKE_CLIENT_ID, "at": "09:00", "steps": [RUN], **fields})


def _Stored(seeded):
    return seeded.get("/api/schedules").json()["schedules"]


def test_ScheduledSlotsStayInOrderAndCannotUseAnotherSlotsPreset(seeded):
    steps = [{**RUN, "account": slot} for slot in ("0", "4")]
    assert _Add(seeded, steps=steps).status_code == 200
    assert _Stored(seeded)[0]["steps"] == steps
    steps[0]["preset"] = {"account": "4", "values": {}}
    assert _Add(seeded, steps=steps).status_code == 422


def test_AScheduleRunsOneOrMoreSteps(seeded):
    assert _Add(seeded).status_code == 200
    assert _Add(seeded, steps=[RUN, RUN]).status_code == 200
    assert _Add(seeded, steps=[]).status_code == 422
    assert [len(schedule["steps"]) for schedule in _Stored(seeded)] == [1, 2]


def test_AScheduleStoredBeforeRunsWereFoldedRunsTheSameSteps(seeded, tmp_path):
    ScheduleStore.Save(tmp_path / "data", [
        {"id": "one", "clientId": FAKE_CLIENT_ID, "action": "run", "data": RUN, "at": "09:00"},
        {"id": "queue", "clientId": FAKE_CLIENT_ID, "action": "run_queue", "data": {"queue": [RUN, RUN]}, "at": "10:00"},
    ])
    assert [(schedule["id"], schedule["steps"]) for schedule in _Stored(seeded)] == [
        ("one", [RUN]), ("queue", [RUN, RUN])]
    assert all(("action" not in schedule) and ("data" not in schedule) for schedule in _Stored(seeded))


def test_AScheduleIsStoredEnabledWithAWakeByDefault(seeded):
    schedule = _Add(seeded, days=[0, 4]).json()["schedule"]
    assert {key: schedule[key] for key in ("clientId", "steps", "at", "days", "wake", "enabled")} == {
        "clientId": FAKE_CLIENT_ID, "steps": [RUN], "at": "09:00", "days": [0, 4], "wake": True, "enabled": True}
    assert _Stored(seeded) == [schedule]


def test_TheListSaysTheManagersLocalTime(seeded):
    before = datetime.now().replace(microsecond=0)
    now = datetime.fromisoformat(seeded.get("/api/schedules").json()["now"])
    assert (now.tzinfo is None) and (before <= now <= datetime.now())


def test_AnUnknownClientIsRefusedButAnOfflineOneIsNot(seeded):
    assert _Add(seeded, clientId=OTHER_CLIENT).status_code == 422
    assert _Add(seeded).status_code == 200


@pytest.mark.parametrize(("sent", "stored"), [("9:00", "09:00"), ("07:30:00", "07:30"), (" 23:59 ", "23:59")])
def test_TimesAreStoredZeroPadded(seeded, sent, stored):
    assert _Add(seeded, at=sent).json()["schedule"]["at"] == stored


@pytest.mark.parametrize("bad", ["", "25:00", "12:60", "noon", "9", "9:5:1:2", "-1:00", "1:2x", "123:00"])
def test_ATimeThatCanNeverFireIsRefused(seeded, bad):
    assert _Add(seeded, at=bad).status_code == 422
    assert _Stored(seeded) == []


def test_DaysOutsideTheWeekAreRefused(seeded):
    assert _Add(seeded, days=[7]).status_code == 422
    assert _Add(seeded, days=[-1]).status_code == 422


def test_AMacroIsRunOnlyAndCannotBeScheduled(seeded):
    single = _Add(seeded, steps=[{"automaton": "Test-Automaton", "macro": "claim_mail"}])
    queued = _Add(seeded, steps=[RUN, {"automaton": "Test-Automaton", "macro": "farm"}])
    assert (single.status_code, queued.status_code) == (400, 400)
    assert "macro:claim_mail needs the game already open" in single.json()["detail"]
    assert _Stored(seeded) == []


def test_PatchIsHeldToTheSameRules(seeded):
    scheduleId = _Add(seeded).json()["schedule"]["id"]
    assert seeded.patch(f"/api/schedules/{scheduleId}", json={"at": "7:5"}).status_code == 200
    assert seeded.patch(f"/api/schedules/{scheduleId}", json={"at": "nope"}).status_code == 422
    assert seeded.patch(f"/api/schedules/{scheduleId}", json={"days": [-1]}).status_code == 422
    assert seeded.patch(f"/api/schedules/{scheduleId}", json={"enabled": False}).json()["schedule"]["enabled"] is False
    assert [(schedule["at"], schedule["enabled"]) for schedule in _Stored(seeded)] == [("07:05", False)]
    assert seeded.patch("/api/schedules/missing", json={"enabled": True}).status_code == 404


def test_DeleteRemovesOnlyThatSchedule(seeded):
    first = _Add(seeded).json()["schedule"]["id"]
    second = _Add(seeded, at="10:00").json()["schedule"]["id"]
    assert seeded.delete(f"/api/schedules/{first}").json() == {"ok": True}
    assert [schedule["id"] for schedule in _Stored(seeded)] == [second]
    assert seeded.delete(f"/api/schedules/{first}").status_code == 404


def _Write(dataDir, schedules):
    ScheduleStore.Save(dataDir, schedules)
    return Scheduler.Scheduler(dataDir)


def _Due(scheduler, *when):
    return [schedule["id"] for schedule in scheduler.Tick(datetime(*when))]


def test_ADueScheduleFiresOncePerMinute(tmp_path):
    scheduler = _Write(tmp_path, [{"id": "a", "clientId": FAKE_CLIENT_ID, "at": "09:00"}])
    assert _Due(scheduler, 2026, 5, 1, 9, 0) == ["a"]
    assert _Due(scheduler, 2026, 5, 1, 9, 0, 40) == []
    assert _Due(scheduler, 2026, 5, 1, 9, 1) == []
    # the next day it fires again
    assert _Due(scheduler, 2026, 5, 2, 9, 0) == ["a"]


def test_AnUnpaddedTimeStoredByHandStillFires(tmp_path):
    assert _Due(_Write(tmp_path, [{"id": "a", "clientId": FAKE_CLIENT_ID, "at": "9:00"}]), 2026, 5, 1, 9, 0) == ["a"]


def test_MalformedEntriesDoNotStopTheGoodOnes(tmp_path):
    scheduler = _Write(tmp_path, ["junk", {"id": "noclient", "at": "09:00"}, {"id": "a", "clientId": "x", "at": "09:00"}])
    assert _Due(scheduler, 2026, 5, 1, 9, 0) == ["a"]


def test_ASchedulesFileThatIsNotAListIsIgnored(tmp_path):
    (tmp_path / ScheduleStore.FILE_NAME).write_text('{"a": 1}', encoding="utf-8")
    assert _Due(Scheduler.Scheduler(tmp_path), 2026, 5, 1, 9, 0) == []


def test_WeekdaysAndDisabledAreRespected(tmp_path):
    # 2026-05-01 is a Friday (4)
    scheduler = _Write(tmp_path, [{"id": "fri", "clientId": "x", "at": "09:00", "days": [4]},
                                  {"id": "mon", "clientId": "x", "at": "09:00", "days": [0]},
                                  {"id": "off", "clientId": "x", "at": "09:00", "enabled": False}])
    assert _Due(scheduler, 2026, 5, 1, 9, 0) == ["fri"]


def test_ADstFallBackDoesNotFireTwice(tmp_path):
    scheduler = _Write(tmp_path, [{"id": "a", "clientId": "x", "at": "02:30"}])
    assert _Due(scheduler, 2026, 10, 25, 2, 30) == ["a"]
    # the clock went back an hour and reads 02:30 again
    assert _Due(scheduler, 2026, 10, 25, 2, 30) == []


def test_TheFiredStateForgetsASchedulethatWasRemoved(tmp_path):
    scheduler = _Write(tmp_path, [{"id": "a", "clientId": "x", "at": "09:00"}])
    assert _Due(scheduler, 2026, 5, 1, 9, 0) == ["a"]
    ScheduleStore.Save(tmp_path, [])
    assert _Due(scheduler, 2026, 5, 1, 9, 0) == []
    ScheduleStore.Save(tmp_path, [{"id": "a", "clientId": "x", "at": "09:00"}])
    # a schedule with the same id put back is a new one
    assert _Due(scheduler, 2026, 5, 1, 9, 0) == ["a"]


def test_TheSchedulerDispatchesWhatIsDueWithItsWake(tmp_path, monkeypatch):
    at = datetime.now().strftime("%H:%M")
    ScheduleStore.Save(tmp_path, [{"id": "a", "clientId": FAKE_CLIENT_ID, "steps": [RUN],
                                   "at": at, "wake": False}])
    monkeypatch.setattr(Scheduler, "TICK_SECONDS", 0)
    sent = []

    async def Dispatch(clientId, action, data, wake):
        sent.append((clientId, action, data, wake))
        return {"ok": True}

    async def Scenario():
        task = asyncio.create_task(Scheduler.RunScheduler(tmp_path, Dispatch))
        while not sent:
            await asyncio.sleep(0.01)
        task.cancel()

    asyncio.run(asyncio.wait_for(Scenario(), 5))
    assert sent == [(FAKE_CLIENT_ID, "run", {"steps": [RUN], "scheduleName": f"Scheduled {at}"}, False)]


def _Restore(seeded, schedules, dryRun=False):
    bundle = {"kind": "automaton-manager-backup", "version": 2, "sections": {"schedules": {"schedules": schedules}}}
    return seeded.post("/api/backups/restore", json={"bundle": bundle, "sections": ["schedules"], "dryRun": dryRun})


def test_ABackupCarriesTheSchedules(seeded):
    schedule = _Add(seeded).json()["schedule"]
    assert seeded.post("/api/backups").status_code == 200
    name = seeded.get("/api/backups").json()["backups"][0]["name"]
    assert seeded.get(f"/api/backups/{name}").json()["sections"]["schedules"] == {"schedules": [schedule]}


def test_ARestoreNormalizesAndSkipsWhatTheRoutesWouldRefuse(seeded):
    result = _Restore(seeded, [
        {"id": "ok", "clientId": FAKE_CLIENT_ID, "at": "9:00", "days": [0, 9, 6], "steps": [RUN]},
        {"id": "never", "clientId": FAKE_CLIENT_ID, "at": "later", "steps": [RUN]},
        {"id": "macro", "clientId": FAKE_CLIENT_ID, "at": "10:00", "data": {"automaton": "Test", "macro": "farm"}},
        {"id": "stranger", "clientId": OTHER_CLIENT, "at": "11:00", "steps": [RUN]},
        {"id": "empty", "clientId": FAKE_CLIENT_ID, "at": "12:00"},
    ]).json()
    assert result["counts"] == {"schedules": {"set": 2}}
    assert [(schedule["id"], schedule["at"], schedule["days"]) for schedule in _Stored(seeded)] == [
        ("ok", "09:00", [0, 6]), ("stranger", "11:00", [])]
    warnings = result["warnings"]
    assert len(warnings) == 4
    assert any("'never'" in warning for warning in warnings)
    assert any(("'macro'" in warning) and ("macro:farm" in warning) for warning in warnings)
    assert any(("'stranger'" in warning) and ("isn't currently known" in warning) for warning in warnings)
    assert any(("'empty'" in warning) and ("nothing to run" in warning) for warning in warnings)


def test_ClearEmptiesTheSchedules(seeded):
    _Add(seeded)
    assert seeded.post("/api/backups/clear", json={"sections": ["schedules"]}).status_code == 200
    assert _Stored(seeded) == []

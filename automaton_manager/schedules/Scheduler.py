"""Fires the stored schedules (the firing half of Ultra's manager/scheduler.py), run from the app's lifespan next to the
other pollers: every TICK_SECONDS a Tick reads schedules.json again, so edits apply without a restart, and each
schedule whose HH:MM and weekday match the clock is dispatched like the dashboard's own command, with the optional
Wake-on-LAN first (server.CommandDispatch).

A schedule fires only while the manager runs: one whose minute passed while it was off is not caught up later.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path

from automaton_manager.schedules import ScheduleStore

# a few times a minute, so an HH:MM match is never missed
TICK_SECONDS = 20
MINUTE_STAMP = "%Y-%m-%d %H:%M"

log = logging.getLogger("automaton_manager.server")

# (clientId, action, data, wake) -> the dispatch reply; raises when it fails
type Dispatch = Callable[[str, str, dict, bool], Awaitable[dict]]


class Scheduler:
    def __init__(self, dataDir: Path) -> None:
        self._dataDir = dataDir
        # {id: minute it last fired for}: keyed, not cleared, or a DST fall-back would fire it twice
        self._fired: dict[str, str] = {}

    def Tick(self, now: datetime) -> list[dict]:
        """The schedules due at `now`, each only once per minute."""
        stamp = now.strftime(MINUTE_STAMP)
        hhmm, weekday = now.strftime("%H:%M"), now.weekday()
        schedules = ScheduleStore.Load(self._dataDir)
        if not isinstance(schedules, list):
            log.warning("%s is not a list; ignoring it", ScheduleStore.FILE_NAME)
            return []
        live = set()
        due = []
        for schedule in schedules:
            # a hand-edited or truncated entry
            if (not isinstance(schedule, dict)) or (not schedule.get("clientId")):
                continue
            scheduleId = str(schedule.get("id"))
            live.add(scheduleId)
            if (not schedule.get("enabled", True)) or (ScheduleStore.NormalizeAt(schedule.get("at")) != hhmm):
                continue
            days = schedule.get("days") or []
            if (days and (weekday not in days)) or (self._fired.get(scheduleId) == stamp):
                continue
            self._fired[scheduleId] = stamp
            due.append(schedule)
        # bound the map
        for scheduleId in [key for key in self._fired if key not in live]:
            del self._fired[scheduleId]
        return due


async def _Fire(schedule: dict, dispatch: Dispatch) -> None:
    steps = schedule.get("steps") or []
    log.info("scheduler firing '%s': %d step(s) on %s", schedule.get("id"), len(steps), schedule.get("clientId"))
    try:
        source = schedule.get("name") or f"Scheduled {ScheduleStore.NormalizeAt(schedule.get('at'))}"
        data = {"steps": steps, "scheduleName": source}
        result = await dispatch(schedule["clientId"], "run", data, schedule.get("wake", True))
    except Exception as error:
        log.warning("scheduled '%s' failed: %s", schedule.get("id"), getattr(error, "detail", error))
        return
    log.info("scheduled '%s' result: %s", schedule.get("id"), result)


async def RunScheduler(dataDir: Path, dispatch: Dispatch) -> None:
    scheduler = Scheduler(dataDir)
    log.info("scheduler started (%d schedule(s))", len(ScheduleStore.Load(dataDir)))
    # the dispatches in flight: a task nothing holds can be collected mid-run
    firing: set[asyncio.Task] = set()
    while True:
        await asyncio.sleep(TICK_SECONDS)
        # one bad entry must not stop every future schedule
        try:
            due = await asyncio.to_thread(scheduler.Tick, datetime.now())
        except Exception as error:
            log.warning("scheduler tick failed: %s", error)
            continue
        for schedule in due:
            task = asyncio.create_task(_Fire(schedule, dispatch))
            firing.add(task)
            task.add_done_callback(firing.discard)

"""The calendar's background task, run from the app's lifespan: every TICK_SECONDS one CalendarService.Tick in a
worker thread (network and file I/O stay off the event loop). The sources themselves are fetched only when due
(every calendarPollHours of server.json, 6 h by default; ~10 min after a failure), so the short tick is what keeps
reminders and pruning on time."""

from __future__ import annotations

import asyncio
import logging

from automaton_manager.eventcalendar.CalendarService import CalendarService

log = logging.getLogger("automaton_manager.calendar")

TICK_SECONDS = 60


async def RunPoller(service: CalendarService) -> None:
    while True:
        try:
            due = await asyncio.to_thread(service.Tick)
            if due:
                log.info("calendar reminders due: %s", ", ".join(due))
        except Exception as error:
            log.warning("calendar tick failed: %s", error)
        await asyncio.sleep(TICK_SECONDS)

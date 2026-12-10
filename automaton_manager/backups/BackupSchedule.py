"""Scheduled backups (Ultra's BackupRunner), run from the app's lifespan next to the calendar poller: every
TICK_SECONDS one Tick in a worker thread, reading the schedule from the live server.json settings so a change in
Settings applies without a restart.

The schedule is checked against the clock, not counted in ticks: a manager that was off for longer than the interval
backs up as soon as it starts.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable

from automaton_manager.backups import BackupFiles
from automaton_manager.server.ServerContext import ServerContext

log = logging.getLogger("automaton_manager.server")

TICK_SECONDS = 60
# after a failed backup: the next try, at most (capped by the interval)
RETRY_SECONDS = 3600
HOUR = 3600
MIN_INTERVAL_HOURS = 1
MAX_INTERVAL_HOURS = 720
MIN_KEEP = 1
MAX_KEEP = 999


class BackupSchedule:
    def __init__(self, context: ServerContext, clock: Callable[[], float] = time.time) -> None:
        self._context = context
        self._clock = clock
        # in memory, so a restart retries at once
        self._retryAt = 0.0

    def Tick(self) -> str | None:
        """The name of the backup written, or None when none was due."""
        config = self._context.config
        if not config.backupAuto:
            return None
        dueAfter = max(0.0, float(config.backupIntervalHours)) * HOUR
        now = self._clock()
        if ((now - float(config.backupAutoLast)) < dueAfter) or (now < self._retryAt):
            return None
        try:
            name = BackupFiles.WriteBackup(self._context, BackupFiles.ORIGIN_AUTO)
        except Exception:
            self._retryAt = now + min(RETRY_SECONDS, dueAfter)
            raise
        self._retryAt = 0.0
        config.backupAutoLast = self._clock()
        config.Save(self._context.dataDir)
        log.info("automatic backup written: %s", name)
        return name


async def RunBackups(context: ServerContext) -> None:
    schedule = BackupSchedule(context)
    while True:
        # one bad tick must not end every later backup
        try:
            await asyncio.to_thread(schedule.Tick)
        except Exception as error:
            log.warning("backup tick failed: %s", error)
        await asyncio.sleep(TICK_SECONDS)

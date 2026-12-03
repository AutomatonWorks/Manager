"""Settings > General > Backup: back up now, the stored backups, restore, clear, and the automatic backup schedule.
Restore and Clear take a dryRun first, which reports what they would change without writing anything.

  GET  /api/backups                  -> {backups: [{name, at, size, origin}]}, newest first
  POST /api/backups                  -> {name}: a manual backup stored now
  GET  /api/backups/settings         -> {auto, intervalHours, keep, last}
  PUT  /api/backups/settings         ScheduleBody -> the same
  POST /api/backups/restore          RestoreBody  -> {counts: {section: {...}}, warnings: [text]}
  POST /api/backups/clear            ClearBody    -> the same
  GET  /api/backups/{name}           -> the stored bundle
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from automaton_manager.backups import BackupBundle, BackupFiles, BackupSchedule
from automaton_manager.backups.BundleFormat import SECTIONS, BadBundle, CheckSections
from automaton_manager.server import ServerContext

log = logging.getLogger("automaton_manager.server")

router = APIRouter()


class ScheduleBody(BaseModel):
    auto: bool
    intervalHours: float
    keep: int


class RestoreBody(BaseModel):
    bundle: dict
    sections: list[str] = list(SECTIONS)
    dryRun: bool = False


class ClearBody(BaseModel):
    sections: list[str] = list(SECTIONS)
    dryRun: bool = False


def _Schedule(request: Request) -> dict:
    config = ServerContext.FromRequest(request).config
    return {"auto": config.backupAuto, "intervalHours": config.backupIntervalHours, "keep": config.backupKeep,
            "last": config.backupAutoLast}


def _Apply(request: Request, bundle: dict, sections: list[str], dryRun: bool) -> dict:
    try:
        return BackupBundle.Apply(ServerContext.FromRequest(request), bundle, CheckSections(sections), dryRun)
    except BadBundle as error:
        raise HTTPException(422, str(error)) from error


@router.get("/api/backups")
def ListBackups(request: Request) -> dict:
    return {"backups": BackupFiles.ListBackups(ServerContext.FromRequest(request).dataDir)}


@router.post("/api/backups")
def BackUpNow(request: Request) -> dict:
    name = BackupFiles.WriteBackup(ServerContext.FromRequest(request), BackupFiles.ORIGIN_MANUAL)
    log.info("backup stored: %s", name)
    return {"name": name}


# registered before /api/backups/{name}: routes match in order, and {name} would take "settings"
@router.get("/api/backups/settings")
def GetSchedule(request: Request) -> dict:
    return _Schedule(request)


@router.put("/api/backups/settings")
def SetSchedule(body: ScheduleBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    config = context.config
    wasOff = not config.backupAuto
    config.backupAuto = body.auto
    config.backupIntervalHours = max(BackupSchedule.MIN_INTERVAL_HOURS,
                                     min(BackupSchedule.MAX_INTERVAL_HOURS, body.intervalHours))
    config.backupKeep = max(BackupSchedule.MIN_KEEP, min(BackupSchedule.MAX_KEEP, body.keep))
    # turning it on backs up now, not one interval from now
    if wasOff and config.backupAuto:
        config.backupAutoLast = 0.0
    config.Save(context.dataDir)
    return _Schedule(request)


@router.post("/api/backups/restore")
def Restore(body: RestoreBody, request: Request) -> dict:
    result = _Apply(request, body.bundle, body.sections, body.dryRun)
    log.info("backup %s: %s", "previewed" if body.dryRun else "restored", result["counts"])
    return result


@router.post("/api/backups/clear")
def Clear(body: ClearBody, request: Request) -> dict:
    result = _Apply(request, BackupBundle.EmptyBundle(), body.sections, body.dryRun)
    log.info("backup %s: %s", "clear previewed" if body.dryRun else "cleared", result["counts"])
    return result


@router.get("/api/backups/{name}")
def ReadBackup(name: str, request: Request) -> object:
    try:
        return BackupFiles.ReadBackup(ServerContext.FromRequest(request).dataDir, name)
    except BackupFiles.NotABackup as error:
        raise HTTPException(400, "not a backup file") from error
    except OSError as error:
        raise HTTPException(404, "no such backup") from error

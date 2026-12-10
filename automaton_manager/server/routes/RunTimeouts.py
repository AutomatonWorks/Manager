"""Settings > General: the run timeouts every PC's runs get (shared.RunTimeouts), kept in server.json and sent with
each run order (server.CommandDispatch).

  GET /api/run_timeouts   -> {launchTimeout, stallTimeout}
  PUT /api/run_timeouts   {launchTimeout?, stallTimeout?} -> {launchTimeout, stallTimeout}; 422 with the reason when
                          a value is not a whole number of seconds from 0 to 86400
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Body, HTTPException, Request

from automaton_manager.server import ServerContext
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.shared import RunTimeouts

log = logging.getLogger("automaton_manager.server")
router = APIRouter()


def Current(config: ServerConfig) -> dict[str, int]:
    return {"launchTimeout": config.launchTimeout, "stallTimeout": config.stallTimeout}


@router.get("/api/run_timeouts")
def GetRunTimeouts(request: Request) -> dict:
    return Current(ServerContext.FromRequest(request).config)


@router.put("/api/run_timeouts")
def SetRunTimeouts(request: Request, body: object = Body(...)) -> dict:
    context = ServerContext.FromRequest(request)
    try:
        timeouts = RunTimeouts.Check(body, Current(context.config))
    except RunTimeouts.BadTimeouts as error:
        raise HTTPException(422, str(error)) from error
    context.config.launchTimeout = timeouts["launchTimeout"]
    context.config.stallTimeout = timeouts["stallTimeout"]
    context.config.Save(context.dataDir)
    log.info("run timeouts set: run time limit %ds, stall %ds", timeouts["launchTimeout"], timeouts["stallTimeout"])
    return timeouts

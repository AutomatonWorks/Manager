"""POST /api/clients/{clientId}/command: the dashboard's orders for one PC, the same route and reply shape as Ultra.

  {"action": "run", "data": {"automaton": <app>, "mode": <key>, "onFinish": ..., "ignoreLocks"?: true}
                            | {"automaton": <app>, "macro": <id>, "pick": {...}, "onFinish": ..., "ignoreLocks"?: true}}
  pick (macros only, optional): a flat object of up to 8 named whole numbers, ZZZ: typeId, stageId, amount, espresso
  onFinish (optional, "none" when absent): none | minimize | close | sleep, what happens to the game afterwards
  ignoreLocks (optional): the automaton treats every lock as open for this run only ("Run anyway")
  {"action": "run_queue", "data": {"queue": [{"automaton": <app>, "mode": <key>, "onFinish": ..., "preset"?: ...,
                                              "ignoreLocks"?: true}]}}
  {"action": "stop"}                                    halts the run at the step it is on
  {"action": "close_game", "data": {"automaton": <app>}}
  {"action": "start_automaton", "data": {"automaton": <app>}}   beside its game, opened without it
  {"action": "settings", "data": {"automaton": <app>, "request": {"op": ..., ...}}}   op "locks": an account's locks
  {"action": "refresh"}
  {"action": "get_log"}                                 the client's run log so far (the Log button)
  {"action": "export_gacha", "data": {"game": <game key>}}   the banner card's Export pull history, run on that PC
  {"action": "gacha_result"}                            how that export is going (polled)
  {"action": "game_audio", "data": {"automaton": <app>, "mute"?: bool}}   the game's mute in that PC's volume mixer,
                                                        read when mute is absent: result {"muted": bool | null}
  wake (optional, false): a PC that is not connected is woken (Wake-on-LAN) and waited for, up to wakeTimeout seconds
-> {"ok": true, "woke": bool, "result": <the agent's reply>}; 409 when the PC is not connected, 504 when it never
answers (server.CommandDispatch has the rest). Modes and macros go by key, never by number or position; a queue holds
launch modes only. A run or a queue carries the run timeouts of Settings > General
(routes.RunTimeouts). Every settings write is logged on the manager too.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel

from automaton_manager.server import CommandDispatch, ServerContext

router = APIRouter()


class CommandRequest(BaseModel):
    action: str
    data: dict = {}
    timeout: float = CommandDispatch.DEFAULT_TIMEOUT
    wake: bool = False
    wakeTimeout: float = CommandDispatch.DEFAULT_WAKE_TIMEOUT


@router.post("/api/clients/{clientId}/command")
async def Command(clientId: str, body: CommandRequest, request: Request) -> dict:
    return await CommandDispatch.Dispatch(ServerContext.FromRequest(request), clientId, body.action, body.data,
                                          body.timeout, body.wake, body.wakeTimeout)

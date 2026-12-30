"""POST /api/clients/{clientId}/command: the dashboard's orders for one PC, the same route and reply shape as Ultra.

  {"action": "run", "data": {"steps": [<step>, ...]}}   one run; a single Run is a list of one, a queue a list of n
  step: {"automaton": <app>, "mode": <key>, "preset"?: {...}} | {"automaton": <app>, "macro": <id>, "pick"?: {...}},
        plus "onFinish"?, "waitForUser"? (before another step) and "ignoreLocks"?
  pick (macros only, optional): a flat object of up to 8 named whole numbers, ZZZ: typeId, stageId, amount, espresso
  preset (launch modes only, optional): a stage written to the account right before the step
  onFinish (optional, "none" when absent): none | minimize | close | sleep, what happens to the game afterwards; sleep
  only at the end of the run
  ignoreLocks (optional): the automaton treats every lock as open for that step only ("Run anyway")
  {"action": "stop"}                                    halts the run at the step it is on
  {"action": "close_game", "data": {"automaton": <app>}}
  {"action": "start_automaton", "data": {"automaton": <app>}}   beside its game, opened without it
  {"action": "settings", "data": {"automaton": <app>, "request": {"op": ..., ...}}}   op "locks": an account's locks
  {"action": "refresh"}
  {"action": "get_log"}                                 the client's run log so far (the Log button)
  {"action": "export_gacha", "data": {"game": <game key>}}   the banner card's Export pull history, run on that PC
  {"action": "gacha_result"}                            how that export is going (polled)
  {"action": "game_audio", "data": {"automaton"?: <app>, "mute"?: bool}}   the game's mute in that PC's volume mixer,
                                                        read when mute is absent: result {"muted": bool | null};
                                                        no automaton = the game in front (the player's)
  {"action": "self_update"}                             the web's update card: that PC's app downloads its update
                                                        and restarts into it (result {"ok", "detail"?})
  {"action": "power", "data": {"action": "sleep" | "hibernate" | "shutdown" | "restart"}}   the PC's power menu:
                                                        the agent stops any run and does it about 2 s after its reply
                                                        (result {"ok", "action"}); refused when that PC cannot (its
                                                        clients entry lists "power"); 422 for any other action
  wake (optional, false): a PC that is not connected is woken (Wake-on-LAN) and waited for, up to wakeTimeout seconds
-> {"ok": true, "woke": bool, "result": <the agent's reply>}; 409 when the PC is not connected, 504 when it never
answers (server.CommandDispatch has the rest). Modes and macros go by key, never by number or position; a macro runs
on its own. A run carries the run timeouts of Settings > General
(routes.RunTimeouts). Every settings write is logged on the manager too.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel

from automaton_manager.server import ServerContext
from automaton_manager.server.clients import CommandDispatch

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

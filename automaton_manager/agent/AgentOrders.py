"""The orders the manager sends this PC's agent (WireProtocol.COMMAND) and their replies.

  {"order": "run", "runId": <id>, "steps": [{"automaton": <app>, "kind": "launch" | "accountLaunch" | "macro",
   "target": <key or id>, "account": <local slot id, required only for accountLaunch>,
   "onFinish": "none" | "minimize" | "close" | "sleep" | "wait", "pick": {"typeId": 3, ...},
   "preset": {"account": <id>, "values": {...}}, "ignoreLocks": true}]}
                                               one run is a queue of steps; a single Run is a queue of one
                                               pick: optional, macros only (a stage pick, see StagePick)
                                               preset: optional, launch modes only, written to the account before
                                               the step
                                               ignoreLocks: optional, every lock open for that step only
  timeouts: {"launchTimeout": <s>, "stallTimeout": <s>} (shared.RunTimeouts); the defaults when absent
  dummy: true                                  Dummy mode: every step runs on the dummy automaton (DummyRun)
  {"order": "stop"}                            halts the run at the step it is on
  {"order": "closeGame", "automaton": <app>}   force-closes that automaton's game (no automaton: every game)
  {"order": "startAutomaton", "automaton": <app>}   starts the automaton beside its open game
  {"order": "settings", "automaton": <app>, "request": {"op": "accounts" | "schema" | "read" | "write" | "locks", ...}}
                                               locks: {"op": "locks", "account": <id>} -> {"ok", "locks", "macros"}
  {"order": "refresh"}                         re-reads the manifests (an automaton was updated)
  {"order": "getLog"}                          what the run has logged so far: {"ok", "running", "lines": [{t, level,
                                               msg}]}
  {"order": "exportGacha", "game": <game key>}  starts the pull history export (GachaExport): {"ok", "running", "game"}
  {"order": "gachaResult"}                     how it is going: {"running", "ok", "url", "error", "hint", "output", ...}
  {"order": "gameAudio", "automaton": <app>, "mute": true | false}   the game's mute in the volume mixer (GameMute);
                                               mute absent only reads it: {"ok", "muted": true | false | null}
  {"order": "selfUpdate"}                      downloads this PC's app update and restarts into it; answered by the
                                               agent itself (Agent._SelfUpdate), never by Handle

A run is accepted at once and goes on in the run engine; how it went comes back as the run state
(WireProtocol.RUN_EVENT). The other replies are the automaton's or the agent's own, or {"ok": false, "error":
"refused" | "failed", "detail": "..."} when the agent would not or could not pass the order on.
"""

from __future__ import annotations

import logging

from automaton_manager.agent.accounts.GachaExport import EXPORT
from automaton_manager.agent.automatons.LocalAutomatons import RUN_KINDS, LocalAutomatons, OrderRefused
from automaton_manager.agent.games import GameActions, GameMute, GamePresence
from automaton_manager.agent.runs.RunEngine import RunEngine
from automaton_manager.agent.runs.RunSteps import RunSettings, RunStep
from automaton_manager.shared import RunAccount, RunTimeouts, StagePick
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

log = logging.getLogger("automaton_manager.agent")


def _Text(order: dict, key: str) -> str:
    value = order.get(key)
    if not isinstance(value, str):
        raise OrderRefused(f"{key} is missing")
    return value


def _Pick(order: dict) -> dict[str, int] | None:
    if "pick" not in order:
        return None
    try:
        return StagePick.Check(order["pick"])
    except StagePick.BadPick as error:
        raise OrderRefused(str(error)) from error


def _IgnoreLocks(order: dict) -> bool:
    return order.get("ignoreLocks") is True


def _Finish(order: dict) -> str:
    # a step that names no finish action means "do nothing", never something stored elsewhere
    return str(order.get("onFinish") or "none")


def _RunStep(raw: object) -> RunStep:
    if not isinstance(raw, dict):
        raise OrderRefused("a run step is not an object")
    kind = _Text(raw, "kind")
    try:
        account = RunAccount.Target(raw, kind == "accountLaunch")
    except ValueError as error:
        raise OrderRefused(str(error)) from error
    if kind == "accountLaunch":
        if account is None:
            raise OrderRefused("missing launch account")
        kind = "launch"
    if kind not in RUN_KINDS:
        raise OrderRefused(f"unknown run kind {kind}")
    pick = _Pick(raw)
    if (pick is not None) and (kind != "macro"):
        raise OrderRefused("only a macro takes a stage pick")
    preset = raw.get("preset") if isinstance(raw.get("preset"), dict) else None
    if (preset is not None) and (kind != "launch"):
        raise OrderRefused("only a launch mode takes a preset")
    finish = _Finish(raw)
    return RunStep(_Text(raw, "automaton"), kind, _Text(raw, "target"), "none" if finish == "wait" else finish,
                   pick=pick, preset=preset, ignoreLocks=_IgnoreLocks(raw), account=account, waitForUser=finish == "wait")


def _RunSteps(order: dict) -> list[RunStep]:
    steps = order.get("steps")
    if (not isinstance(steps, list)) or (not steps):
        raise OrderRefused("steps is missing")
    return [_RunStep(raw) for raw in steps]


def _StartAutomaton(automatons: LocalAutomatons, name: str) -> dict:
    automaton = automatons.Lookup(name)
    if automaton is None:
        return {"ok": False, "error": "failed", "detail": f"unknown automaton '{name}'"}
    error = GamePresence.StartAutomaton(automatons.platform, automaton)
    if error:
        log.warning("Could not start %s: %s", name, error)
        return {"ok": False, "error": "failed", "detail": error}
    log.info("Started %s beside its open game.", name, extra=SHOWN_IN_WINDOW)
    return {"ok": True}


def _Settings(order: dict) -> RunSettings:
    try:
        timeouts = RunTimeouts.Check(order.get("timeouts") or {}, RunTimeouts.Defaults())
    except RunTimeouts.BadTimeouts as error:
        raise OrderRefused(str(error)) from error
    return RunSettings(launchTimeout=timeouts["launchTimeout"], stallTimeout=timeouts["stallTimeout"],
                       dummy=(order.get("dummy") is True),
                       source=str(order.get("scheduleName") or ("Retry" if order.get("retry") else "Manual")))


def _RunOrder(engine: RunEngine, order: dict) -> dict:
    return engine.StartRemote(_RunSteps(order), _Text(order, "runId"), settings=_Settings(order))


def _Dispatch(automatons: LocalAutomatons, engine: RunEngine, order: dict) -> dict:
    kind = order.get("order")
    if kind == "run":
        return _RunOrder(engine, order)
    if kind == "stop":
        engine.Stop()
        return {"ok": True, "accepted": "stop"}
    if kind == "closeGame":
        name = order.get("automaton")
        return GameActions.CloseGames(automatons.platform, automatons, name if isinstance(name, str) else None, log)
    if kind == "startAutomaton":
        return _StartAutomaton(automatons, _Text(order, "automaton"))
    if kind == "settings":
        return automatons.Settings(_Text(order, "automaton"), order.get("request"))
    if kind == "refresh":
        automatons.Refresh()
        return {"ok": True}
    if kind == "getLog":
        return engine.LogReply()
    if kind == "exportGacha":
        return EXPORT.Start(order.get("game"))
    if kind == "gachaResult":
        return EXPORT.Result()
    if kind == "gameAudio":
        return _GameAudio(automatons, order)
    raise OrderRefused(f"unknown order {kind}")


def _GameAudio(automatons: LocalAutomatons, order: dict) -> dict:
    mute = order.get("mute")
    if (mute is not None) and not isinstance(mute, bool):
        raise OrderRefused("mute is not true or false")
    return GameMute.GameAudio(automatons.platform, automatons, str(order.get("automaton") or ""), mute)


def Handle(automatons: LocalAutomatons, engine: RunEngine, order) -> dict:
    """Blocking (pipes, processes): the agent calls it off its event loop."""
    if not isinstance(order, dict):
        return {"ok": False, "error": "refused", "detail": "not an order"}
    try:
        return _Dispatch(automatons, engine, order)
    except OrderRefused as refused:
        return {"ok": False, "error": "refused", "detail": str(refused)}
    # the pipe, the command line or the automaton itself failed: the dashboard shows why, the agent keeps going
    except Exception as error:
        log.warning("order %s failed: %s", order.get("order"), error)
        return {"ok": False, "error": "failed", "detail": str(error)}

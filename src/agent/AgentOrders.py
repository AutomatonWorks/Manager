"""The orders the manager sends this PC's agent (WireProtocol.COMMAND) and their replies.

  {"order": "run", "automaton": <app>, "kind": "launch" | "macro", "target": <key or id>, "runId": <id>,
   "onFinish": "none" | "minimize" | "close" | "sleep", "pick": {"typeId": 3, ...}, "ignoreLocks": true}
                                               pick: optional, macros only (a stage pick, see StagePick)
                                               ignoreLocks: optional, every lock open for this run only
  {"order": "runQueue", "runId": <id>, "queue": [{"automaton": <app>, "mode": <key>, "onFinish": ...,
   "preset": {"account": <id>, "values": {...}}, "ignoreLocks": true}]}
                                               preset: optional, written to the account before the step
                                               ignoreLocks: optional, as in run, for that step only
  timeouts (run and runQueue): {"launchTimeout": <s>, "stallTimeout": <s>} (shared.RunTimeouts); the defaults when
  absent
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

A run or a queue is accepted at once and goes on in the run engine; how it went comes back as the run state
(WireProtocol.RUN_EVENT). The other replies are the automaton's or the agent's own, or {"ok": false, "error":
"refused" | "failed", "detail": "..."} when the agent would not or could not pass the order on.
"""

from __future__ import annotations

import logging

from automaton_manager.agent import GameActions, GameMute, GamePresence
from automaton_manager.agent.GachaExport import EXPORT
from automaton_manager.agent.LocalAutomatons import RUN_KINDS, LocalAutomatons, OrderRefused
from automaton_manager.agent.RunEngine import RunEngine
from automaton_manager.agent.RunSteps import RunSettings, RunStep
from automaton_manager.shared import RunTimeouts, StagePick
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


def _RunStep(order: dict) -> RunStep:
    kind = _Text(order, "kind")
    if kind not in RUN_KINDS:
        raise OrderRefused(f"unknown run kind {kind}")
    pick = _Pick(order)
    if (pick is not None) and (kind != "macro"):
        raise OrderRefused("only a macro takes a stage pick")
    return RunStep(_Text(order, "automaton"), kind, _Text(order, "target"), _Finish(order), pick=pick,
                   ignoreLocks=_IgnoreLocks(order))


def _QueueSteps(order: dict) -> list[RunStep]:
    queue = order.get("queue")
    if not isinstance(queue, list):
        raise OrderRefused("queue is missing")
    steps = []
    for raw in queue:
        if not isinstance(raw, dict):
            raise OrderRefused("a queue step is not an object")
        preset = raw.get("preset") if isinstance(raw.get("preset"), dict) else None
        steps.append(RunStep(_Text(raw, "automaton"), "launch", str(raw.get("mode") or ""), _Finish(raw),
                             preset=preset, ignoreLocks=_IgnoreLocks(raw)))
    return steps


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
    return RunSettings(launchTimeout=timeouts["launchTimeout"], stallTimeout=timeouts["stallTimeout"])


def _RunOrder(engine: RunEngine, kind: str, order: dict) -> dict:
    settings = _Settings(order)
    if kind == "run":
        return engine.StartRemote([_RunStep(order)], _Text(order, "runId"), queue=False, settings=settings)
    return engine.StartRemote(_QueueSteps(order), _Text(order, "runId"), queue=True, settings=settings)


def _Dispatch(automatons: LocalAutomatons, engine: RunEngine, order: dict) -> dict:
    kind = order.get("order")
    if kind in ("run", "runQueue"):
        return _RunOrder(engine, kind, order)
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
    return GameMute.GameAudio(automatons.platform, automatons, _Text(order, "automaton"), mute)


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

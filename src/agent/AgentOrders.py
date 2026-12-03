"""The orders the manager sends this PC's agent (WireProtocol.COMMAND) and their replies.

  {"order": "run", "automaton": <app>, "kind": "launch" | "macro", "target": <key or id>, "runId": <id>,
   "pick": {"typeId": 3, ...}}                 pick: optional, macros only (a stage pick, see StagePick)
  {"order": "settings", "automaton": <app>, "request": {"op": "accounts" | "schema" | "read" | "write", ...}}
  {"order": "refresh"}                         re-reads the manifests (an automaton was updated)

The reply is the automaton's own reply, or {"ok": false, "error": "refused" | "failed", "detail": "..."} when the
agent would not or could not pass the order on.
"""

from __future__ import annotations

import logging

from automaton_manager.agent.LocalAutomatons import LocalAutomatons, OrderRefused
from automaton_manager.shared import StagePick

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


def _Dispatch(automatons: LocalAutomatons, order: dict) -> dict:
    kind = order.get("order")
    if kind == "run":
        return automatons.Run(_Text(order, "automaton"), _Text(order, "kind"), _Text(order, "target"),
                              _Text(order, "runId"), _Pick(order))
    if kind == "settings":
        return automatons.Settings(_Text(order, "automaton"), order.get("request"))
    if kind == "refresh":
        automatons.Refresh()
        return {"ok": True}
    raise OrderRefused(f"unknown order {kind}")


def Handle(automatons: LocalAutomatons, order) -> dict:
    """Blocking (pipes, processes): the agent calls it off its event loop."""
    if not isinstance(order, dict):
        return {"ok": False, "error": "refused", "detail": "not an order"}
    try:
        return _Dispatch(automatons, order)
    except OrderRefused as refused:
        return {"ok": False, "error": "refused", "detail": str(refused)}
    # the pipe, the command line or the automaton itself failed: the dashboard shows why, the agent keeps going
    except Exception as error:
        log.warning("order %s failed: %s", order.get("order"), error)
        return {"ok": False, "error": "failed", "detail": str(error)}

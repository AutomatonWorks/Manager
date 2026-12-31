"""The end reports of the current run, or of the last one once it is over, for the dashboard's Report button. Only a
step that reached its automaton's end screen, or was stopped by the user, has one; a step that only logs in has none.

  {runId, total: <steps in the run>, startedAt, endedAt: null until it is over, entries: [<entry>]}
  entry: {step: <its number in the run>, automaton, mode: <the mode's or macro's label>, finishedAt, account,
          header: {heading, subheading, rows: [{label, value}]} | null, items: [{status, name, detail}],
          error: {summary, text} | null}
"""

from __future__ import annotations

import threading
import time


def _Texts(raw: object, keys: tuple[str, ...]) -> dict[str, str]:
    source = raw if isinstance(raw, dict) else {}
    return {key: str(source.get(key) or "") for key in keys}


def _List(raw: object) -> list:
    return raw if isinstance(raw, list) else []


def _Header(raw: object) -> dict | None:
    if not isinstance(raw, dict):
        return None
    rows = [_Texts(row, ("label", "value")) for row in _List(raw.get("rows"))]
    return {**_Texts(raw, ("heading", "subheading")), "rows": rows}


def Clean(raw: list) -> tuple[dict, ...]:
    """The reports as the web reads them, stamped with when they came in: the automaton may be of another version."""
    finishedAt = time.time()
    return tuple({"account": str(report.get("account") or ""), "finishedAt": finishedAt,
                  "header": _Header(report.get("header")),
                  "items": [_Texts(item, ("status", "name", "detail")) for item in _List(report.get("items"))],
                  "error": _Texts(report["error"], ("summary", "text")) if report.get("error") else None}
                 for report in raw if isinstance(report, dict))


class RunReports:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        # replaced as a whole on every change, never edited: the agent sends it from another thread
        self._current: dict | None = None

    def Current(self) -> dict | None:
        with self._lock:
            return self._current

    def Begin(self, runId: str, total: int) -> None:
        with self._lock:
            self._current = {"runId": runId, "total": total, "startedAt": time.time(), "endedAt": None, "entries": []}

    def Add(self, step: int, automaton: str, mode: str, reports: tuple[dict, ...]) -> None:
        added = [{"step": step, "automaton": automaton, "mode": mode, **report} for report in reports]
        with self._lock:
            self._current = {**self._current, "entries": [*self._current["entries"], *added]}

    def End(self) -> None:
        with self._lock:
            self._current = {**self._current, "endedAt": time.time()}

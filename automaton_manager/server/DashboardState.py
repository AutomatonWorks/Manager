"""What the dashboard remembers per client (Ultra's manager/dashboard_state.py): the automaton, mode and end action
picked in its dropdowns, the run queue staged but not sent yet, and the versions dismissed from the update
card, in dashboard_state.json in the data folder.

It lives on the manager, not in each browser, because the dashboard is opened from whichever device is to hand: a
queue staged on the phone has to be there on the desktop, and a reload must not lose it. Small enough to rewrite
whole on every change.

  {"dismissedManagerVersion": <version>, "clients": {<clientId>: {"dismissedClientVersion": <version>,
                             "selection": {automaton, mode, onFinish}, "queue": [step], "queuePresets": {name: [step]},
                             "dismissedUpdates": {<automaton>: <version>}, "updated": <epoch>}}}
  step: {automaton, mode, onFinish, label?, preset?: {account, values}, disabled?: true, waitForUser?: true}
"""

from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path

from automaton_manager.shared.AtomicFile import WriteTextAtomic

FILE_NAME = "dashboard_state.json"
# a staged queue longer than this is a runaway, not a plan
MAX_QUEUE = 50
MAX_QUEUE_NAME = 60
MAX_TEXT = 120
MAX_LABEL = 200
MAX_FINISH = 20
MAX_DISMISSED = 50
# a preset is a few account settings (the stage, the coffee): never a place to park arbitrary data
MAX_PRESET_JSON = 1000

log = logging.getLogger("automaton_manager.server")


def _Empty() -> dict:
    return {"clients": {}}


def _Preset(raw: object) -> dict | None:
    if not isinstance(raw, dict):
        return None
    account, values = raw.get("account"), raw.get("values")
    if (not isinstance(account, str)) or (not isinstance(values, dict)):
        return None
    preset = {"account": account[:MAX_TEXT], "values": values}
    return preset if (len(json.dumps(preset)) <= MAX_PRESET_JSON) else None


def _CleanStep(raw: object) -> dict | None:
    """A queue step is a step of the dashboard's run command; only the fields it reads survive a round trip."""
    if (not isinstance(raw, dict)) or (not raw.get("automaton")):
        return None
    step = {"automaton": str(raw["automaton"])[:MAX_TEXT], "onFinish": str(raw.get("onFinish") or "none")[:MAX_FINISH]}
    if raw.get("mode") is not None:
        step["mode"] = str(raw["mode"])[:MAX_TEXT]
    if isinstance(raw.get("label"), str):
        step["label"] = raw["label"][:MAX_LABEL]
    for key in ("account", "accountName"):
        if key in raw:
            step[key] = str(raw[key])[:MAX_TEXT]
    if raw.get("disabled") is True:
        step["disabled"] = True
    if raw.get("waitForUser") is True:
        step["waitForUser"] = True
    preset = _Preset(raw.get("preset"))
    if preset is not None:
        step["preset"] = preset
    return step


def _CleanSelection(raw: object) -> dict:
    if not isinstance(raw, dict):
        return {}
    return {key: value[:MAX_TEXT] for key in ("automaton", "mode", "onFinish", "account", "accountName")
            if isinstance(value := raw.get(key), str) and value}


def CheckQueuePresets(presets: object) -> None:
    if not isinstance(presets, dict):
        raise TypeError("Expected named queue presets.")
    for name, steps in presets.items():
        if not isinstance(name, str) or not name.strip() or (name != name.strip()) or (len(name) > MAX_QUEUE_NAME):
            raise ValueError(f"Use a preset name of 1 to {MAX_QUEUE_NAME} characters.")
        if not isinstance(steps, list) or not (1 <= len(steps) <= MAX_QUEUE):
            raise ValueError(f"A preset needs 1 to {MAX_QUEUE} steps.")
        for step in steps:
            clean = _CleanStep(step)
            if (not clean) or not clean.get("mode") or (clean != step):
                raise ValueError(f"Invalid step in queue preset {name!r}.")


def _CleanDismissed(raw: object) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    return {str(automaton)[:MAX_TEXT]: version[:MAX_TEXT] for automaton, version in raw.items()
            if isinstance(version, str) and version}


def _MergeDismissed(entry: dict, updates: object) -> None:
    dismissed = {**(entry.get("dismissedUpdates") or {}), **_CleanDismissed(updates)}
    entry["dismissedUpdates"] = dict(list(dismissed.items())[-MAX_DISMISSED:])


class DashboardState:
    def __init__(self, dataDir: Path) -> None:
        self._path = dataDir / FILE_NAME
        self._lock = threading.Lock()

    def Load(self) -> dict:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            return _Empty()
        if (not isinstance(data, dict)) or (not isinstance(data.get("clients"), dict)):
            return _Empty()
        return data

    def _Save(self, data: dict) -> None:
        WriteTextAtomic(self._path, json.dumps(data, ensure_ascii=False, indent=1) + "\n")

    def QueuePresets(self) -> dict:
        return {key: entry["queuePresets"] for key, entry in self.Load()["clients"].items() if entry.get("queuePresets")}

    def EditPreset(self, clientId: str, name: str, previous: list | None, steps: list | None) -> dict:
        with self._lock:
            data = self.Load()
            entry = data["clients"].setdefault(clientId, {})
            presets = entry.setdefault("queuePresets", {})
            if (presets.get(name) != previous) or ((steps is None) and (name not in presets)):
                raise KeyError(name)
            if steps is None:
                del presets[name]
            else:
                presets[name] = steps
            CheckQueuePresets(presets)
            self._Save(data)
            return presets

    def RestorePresets(self, clients: dict) -> None:
        with self._lock:
            data = self.Load()
            for entry in data["clients"].values():
                entry.pop("queuePresets", None)
            for key, presets in clients.items():
                data["clients"].setdefault(key, {})["queuePresets"] = presets
            self._Save(data)

    def Update(self, clientId: str, selection: object = None, queue: object = None,
               dismissedUpdates: object = None) -> dict:
        """Merges one client's slice. Absent keys are left alone, so the browser can save a dropdown change without
        sending the queue back with it. dismissedUpdates is merged per automaton."""
        with self._lock:
            data = self.Load()
            entry = data["clients"].get(clientId) or {}
            if selection is not None:
                entry["selection"] = _CleanSelection(selection)
            if queue is not None:
                steps = [step for raw in (queue if isinstance(queue, list) else []) if (step := _CleanStep(raw))]
                entry["queue"] = steps[:MAX_QUEUE]
            if dismissedUpdates is not None:
                _MergeDismissed(entry, dismissedUpdates)
            entry["updated"] = time.time()
            data["clients"][clientId] = entry
            self._Save(data)
            return entry

    def DismissUpdates(self, manager: str | None, clients: dict[str, str], automatons: dict[str, dict[str, str]]) -> None:
        """Save the releases visible at click time together, leaving picks and queues intact."""
        with self._lock:
            data = self.Load()
            if manager:
                data["dismissedManagerVersion"] = manager[:MAX_TEXT]
            for clientId in clients.keys() | automatons.keys():
                entry = data["clients"].setdefault(clientId, {})
                if clients.get(clientId):
                    entry["dismissedClientVersion"] = clients[clientId][:MAX_TEXT]
                if clientId in automatons:
                    _MergeDismissed(entry, automatons[clientId])
                entry["updated"] = time.time()
            self._Save(data)

    def Forget(self, clientId: str) -> None:
        """A client removed from the dashboard takes its staged queue with it. A failed write is only logged: the
        client itself is already gone by then."""
        with self._lock:
            data = self.Load()
            if data["clients"].pop(clientId, None) is None:
                return
            try:
                self._Save(data)
            except OSError as error:
                log.warning("could not write %s: %s", FILE_NAME, error)

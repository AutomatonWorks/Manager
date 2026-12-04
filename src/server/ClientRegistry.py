"""The client agents the manager knows: the connected ones, and the ones seen before (known_clients.json in the
data folder), so a PC that is asleep still shows on the dashboard, greyed, with what it had.

Persisted per client: name, version, automatons and when it was last seen. Never anything the agent relays
beyond that (no accounts, no tokens).
"""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from automaton_manager.shared.AtomicFile import WriteTextAtomic

FILE_NAME = "known_clients.json"
PERSISTED = ("name", "version", "automatons", "lastSeen")

log = logging.getLogger("automaton_manager.server")


@dataclass
class ClientRecord:
    clientId: str
    name: str
    version: str
    connectedAt: float
    lastSeen: float
    # as the agent last sent them: [{id, status, manifest?}]
    automatons: list = field(default_factory=list)


class ClientRegistry:
    def __init__(self, dataDir: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._path = None if (dataDir is None) else (dataDir / FILE_NAME)
        self._clients: dict[str, ClientRecord] = {}
        self._known: dict[str, dict] = self._LoadKnown()
        # {clientId: games its pushed HoYoLAB accounts have a UID for}; memory only, the accounts themselves are
        # in hoyolab.AccountStore
        self._accountGames: dict[str, list[str]] = {}
        # {clientId: {run, runStartedAt}}; memory only: a run reported before a restart or a dropped link is stale
        self._runs: dict[str, dict] = {}

    def _LoadKnown(self) -> dict[str, dict]:
        if (self._path is None) or (not self._path.exists()):
            return {}
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            # a list of past PCs is rebuilt by the next connections; the server must still start
            log.warning("%s is unreadable, starting without the known clients: %s", self._path, error)
            return {}
        return raw if isinstance(raw, dict) else {}

    def _Remember(self, record: ClientRecord) -> None:
        self._known[record.clientId] = {key: getattr(record, key) for key in PERSISTED}
        if self._path is not None:
            WriteTextAtomic(self._path, json.dumps(self._known, ensure_ascii=False, indent=1) + "\n")

    def Connect(self, clientId: str, name: str, version: str) -> ClientRecord:
        now = time.time()
        known = self._known.get(clientId, {})
        record = ClientRecord(clientId, name, version, connectedAt=now, lastSeen=now,
                              automatons=list(known.get("automatons", [])))
        with self._lock:
            self._clients[clientId] = record
            # a stale running state from a run whose last report never arrived must not survive a reconnect; the agent
            # sends its current one right after
            self._runs.pop(clientId, None)
            self._Remember(record)
        return record

    def Touch(self, clientId: str) -> None:
        with self._lock:
            record = self._clients.get(clientId)
            if record is not None:
                record.lastSeen = time.time()

    def SetAutomatons(self, clientId: str, automatons: list) -> None:
        with self._lock:
            record = self._clients.get(clientId)
            if record is not None:
                record.automatons = automatons
                self._Remember(record)

    def SetAccountGames(self, clientId: str, accounts: list) -> None:
        games = sorted({game for account in accounts if isinstance(account, dict)
                        for game in (account.get("uids") or {})})
        with self._lock:
            self._accountGames[clientId] = games

    def SetRunState(self, clientId: str, state: dict) -> None:
        """The run engine's state as the agent reported it. Its start is stamped once per run, not per step, so the
        dashboard shows how long the whole run has been going."""
        with self._lock:
            previous = self._runs.get(clientId, {})
            wasRunning = (previous.get("run") or {}).get("state") == "running"
            startedAt = None
            if state.get("state") == "running":
                startedAt = previous.get("runStartedAt") if wasRunning else time.time()
            self._runs[clientId] = {"run": state, "runStartedAt": startedAt}

    def Disconnect(self, record: ClientRecord) -> None:
        """Only removes this connection: a client that reconnected meanwhile keeps its new record."""
        with self._lock:
            if self._clients.get(record.clientId) is record:
                del self._clients[record.clientId]
                self._Remember(record)

    def Forget(self, clientId: str) -> bool:
        """Drops a known client from the dashboard; a connected one stays until it leaves."""
        with self._lock:
            if clientId not in self._known:
                return False
            del self._known[clientId]
            if self._path is not None:
                WriteTextAtomic(self._path, json.dumps(self._known, ensure_ascii=False, indent=1) + "\n")
            return True

    def List(self) -> list[dict]:
        """Every known client, connected or not: {clientId, name, version, online, connectedAt, lastSeen,
        automatons, accountGames, run, runAge}. An offline client keeps the automatons it last had; their state is
        only valid while online. run (the engine's state) and runAge (seconds since the run started) are None
        offline."""
        with self._lock:
            entries = [{**asdict(record), "online": True} for record in self._clients.values()]
            for clientId, known in self._known.items():
                if clientId not in self._clients:
                    entries.append({"clientId": clientId, "name": known.get("name", ""),
                                    "version": known.get("version", ""), "online": False, "connectedAt": None,
                                    "lastSeen": known.get("lastSeen", 0), "automatons": known.get("automatons", [])})
            now = time.time()
            for entry in entries:
                entry["accountGames"] = list(self._accountGames.get(entry["clientId"], []))
                entry.update(self._RunFields(entry["clientId"], entry["online"], now))
        return sorted(entries, key=lambda entry: str(entry["name"]).lower())

    def _RunFields(self, clientId: str, online: bool, now: float) -> dict:
        run = self._runs.get(clientId) if online else None
        if run is None:
            return {"run": None, "runAge": None}
        startedAt = run["runStartedAt"]
        return {"run": dict(run["run"]), "runAge": None if (startedAt is None) else round(now - startedAt, 1)}

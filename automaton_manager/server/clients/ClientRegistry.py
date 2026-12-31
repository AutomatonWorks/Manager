"""The client agents the manager knows: the connected ones, and the ones seen before (known_clients.json in the
data folder), so a PC that is asleep still shows on the dashboard, greyed, with what it had.

Persisted per client: name, version, MAC (for Wake-on-LAN), LAN IPv4 (for the host probe), automatons and when it
was last seen. Never anything the agent relays beyond that (no accounts, no tokens).
"""

from __future__ import annotations

import ipaddress
import json
import logging
import secrets
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from automaton_manager.server.clients.RunHistory import RunHistory
from automaton_manager.shared import WireProtocol
from automaton_manager.shared.AtomicFile import WriteTextAtomic

FILE_NAME = "known_clients.json"
PERSISTED = ("name", "version", "mac", "ip", "automatons", "lastSeen")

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
    # the NIC the agent reaches the LAN through, "AA:BB:CC:DD:EE:FF"; "" until one reported it
    mac: str = ""
    # the IPv4 the agent reaches the LAN from, as it reported it; "" until one did
    ip: str = ""
    # the power menu actions this PC reported (WireProtocol.POWER_ACTIONS); memory only
    power: list = field(default_factory=list)
    # whether its app sends the runs' reports (WireProtocol.FEATURE_RUN_REPORT); memory only
    reportsRuns: bool = False


def ProbeableIp(value: str) -> str:
    """The address when the host probe may ping it, else "": an IPv4 that is not loopback or unspecified, which
    would answer for the manager itself rather than the PC."""
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return ""
    if (address.version != 4) or address.is_loopback or address.is_unspecified:
        return ""
    return str(address)


def _PowerActions(value: object) -> list[str]:
    """HELLO's power list as the known actions, in the menu's order; anything else is none."""
    if not isinstance(value, list):
        return []
    return [action for action in WireProtocol.POWER_ACTIONS if action in value]


def _Manifests(entries: list) -> list:
    return [(entry.get("id"), entry.get("manifest")) for entry in entries if isinstance(entry, dict)]


class ClientRegistry:
    def __init__(self, dataDir: Path | None = None) -> None:
        self._lock = threading.RLock()
        self._manifestRevision = secrets.token_hex(12)
        self._path = None if (dataDir is None) else (dataDir / FILE_NAME)
        self._clients: dict[str, ClientRecord] = {}
        self._known: dict[str, dict] = self._LoadKnown()
        # {clientId: games its pushed HoYoLAB accounts have a UID for}; memory only, the accounts themselves are
        # in hoyolab.AccountStore
        self._accountGames: dict[str, list[str]] = {}
        # {clientId: {run, runStartedAt}}; memory only: a run reported before a restart or a dropped link is stale
        self._runs: dict[str, dict] = {}
        # {clientId: whether its PC answered the last ping}; memory only, see server.HostProbe
        self._reachable: dict[str, bool] = {}
        # {clientId: its app update as it reported it (WireProtocol.UPDATE)}; memory only, sent again on connect
        self._updates: dict[str, dict] = {}
        self.history = RunHistory(dataDir) if dataDir is not None else None
        # Live reports take precedence over the last completed run on disk.
        self._runReports: dict[str, dict] = {}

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

    def Connect(self, clientId: str, name: str, version: str, mac: str = "", ip: str = "",
                power: object = None) -> ClientRecord:
        now = time.time()
        known = self._known.get(clientId, {})
        # an agent that sent no MAC or IP this time keeps the last one it did
        record = ClientRecord(clientId, name, version, connectedAt=now, lastSeen=now,
                              automatons=list(known.get("automatons", [])), mac=mac or known.get("mac", ""),
                              ip=ProbeableIp(ip) or known.get("ip", ""), power=_PowerActions(power))
        with self._lock:
            self._clients[clientId] = record
            # what the probe saw while it was away says nothing once it is back
            self._reachable.pop(clientId, None)
            # a stale running state from a run whose last report never arrived must not survive a reconnect; the agent
            # sends its current one right after
            self._runs.pop(clientId, None)
            self._updates.pop(clientId, None)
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
                if _Manifests(record.automatons) != _Manifests(automatons):
                    self._manifestRevision = secrets.token_hex(12)
                record.automatons = automatons
                self._Remember(record)

    def SetAccountGames(self, clientId: str, accounts: list) -> None:
        games = sorted({game for account in accounts if isinstance(account, dict)
                        for game in (account.get("uids") or {})})
        with self._lock:
            self._accountGames[clientId] = games

    def SetRunState(self, clientId: str, state: dict) -> bool:
        """The run engine's state as the agent reported it. Its start is stamped once per run, not per step, so the
        dashboard shows how long the whole run has been going. True when this ends a run that was going."""
        with self._lock:
            previous = self._runs.get(clientId, {})
            wasRunning = (previous.get("run") or {}).get("state") == "running"
            startedAt = None
            if state.get("state") == "running":
                startedAt = previous.get("runStartedAt") if wasRunning else time.time()
            self._runs[clientId] = {"run": state, "runStartedAt": startedAt}
            return wasRunning and (state.get("state") == "idle")

    def SetRunReport(self, clientId: str, report: dict) -> None:
        if self.history is not None:
            self.history.Save(clientId, report)
        with self._lock:
            if (self.history is not None) and (report.get("endedAt") is not None):
                self._runReports.pop(clientId, None)
            else:
                self._runReports[clientId] = report

    def RunReport(self, clientId: str) -> dict:
        """{report, active, supported}: the current run's reports while one goes, else the last one's; None before any.
        supported is False when the connected app is too old to send them."""
        with self._lock:
            record = self._clients.get(clientId)
            if (record is not None) and (not record.reportsRuns):
                return {"report": None, "active": False, "supported": False}
            report = self._runReports.get(clientId)
            run = self._runs.get(clientId, {}).get("run") or {}
            active = (record is not None) and (run.get("state") == "running") and (report is not None) and (
                report.get("endedAt") is None)
        if (report is None) and (self.history is not None):
            report = self.history.Last(clientId)
        return {"report": report, "active": active, "supported": True}

    def Name(self, clientId: str) -> str:
        with self._lock:
            record = self._clients.get(clientId)
            return clientId if (record is None) else (record.name or clientId)

    def SetUpdate(self, clientId: str, update: dict | None) -> None:
        with self._lock:
            if update is None:
                self._updates.pop(clientId, None)
            else:
                self._updates[clientId] = update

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
            self._runReports.pop(clientId, None)
            self._manifestRevision = secrets.token_hex(12)
            if self._path is not None:
                WriteTextAtomic(self._path, json.dumps(self._known, ensure_ascii=False, indent=1) + "\n")
        if self.history is not None:
            self.history.Forget(clientId)
        return True

    def OfflineWithIp(self) -> list[tuple[str, str]]:
        """[(clientId, ip)] for every known client that is not connected and has a last known IP."""
        with self._lock:
            return [(clientId, known["ip"]) for clientId, known in self._known.items()
                    if (clientId not in self._clients) and known.get("ip")]

    def SetHostReachable(self, clientId: str, reachable: bool) -> None:
        with self._lock:
            self._reachable[clientId] = reachable

    def MacFor(self, clientId: str) -> str | None:
        with self._lock:
            record = self._clients.get(clientId)
            mac = record.mac if (record is not None) else self._known.get(clientId, {}).get("mac", "")
        return mac or None

    def Poll(self, revision: str) -> dict:
        with self._lock:
            clients = self.List()
            current = self._manifestRevision
        if revision == current:
            for client in clients:
                client["automatons"] = [{k: v for k, v in entry.items() if k != "manifest"}
                                        for entry in client["automatons"]]
        return {"clients": clients, "manifestRevision": current}

    def List(self) -> list[dict]:
        """Every known client, connected or not: {clientId, name, version, mac, ip, online, connectedAt, lastSeen,
        automatons, accountGames, run, runAge, hostReachable, update, power}. An offline client keeps the automatons it last had; their state is
        only valid while online. run (the engine's state) and runAge (seconds since the run started) are None
        offline; hostReachable (its PC answers a ping: on, with the agent not running) is None online. update: the
        app update it reported ({available, state, error?}), None offline or with none. power: the power menu actions
        it can do, [] offline or from an agent that reports none."""
        with self._lock:
            # Agent snapshots are replaced as a unit. Keep their static schemas out of the copy.
            entries = [{**vars(record), "online": True} for record in self._clients.values()]
            for clientId, known in self._known.items():
                if clientId not in self._clients:
                    entries.append({"clientId": clientId, "name": known.get("name", ""),
                                    "version": known.get("version", ""), "mac": known.get("mac", ""), "ip": known.get("ip", ""),
                                    "online": False, "connectedAt": None, "lastSeen": known.get("lastSeen", 0),
                                    "automatons": known.get("automatons", []), "power": []})
            now = time.time()
            for entry in entries:
                entry["accountGames"] = list(self._accountGames.get(entry["clientId"], []))
                entry["hostReachable"] = None if entry["online"] else self._reachable.get(entry["clientId"], False)
                update = self._updates.get(entry["clientId"]) if entry["online"] else None
                entry["update"] = None if (update is None) else dict(update)
                entry.update(self._RunFields(entry["clientId"], entry["online"], now))
        return sorted(entries, key=lambda entry: str(entry["name"]).lower())

    def _RunFields(self, clientId: str, online: bool, now: float) -> dict:
        run = self._runs.get(clientId) if online else None
        if run is None:
            return {"run": None, "runAge": None}
        startedAt = run["runStartedAt"]
        return {"run": dict(run["run"]), "runAge": None if (startedAt is None) else round(now - startedAt, 1)}

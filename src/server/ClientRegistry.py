"""The client agents connected right now. In memory only: a client that leaves is gone from the list."""

from __future__ import annotations

import threading
import time
from dataclasses import asdict, dataclass, field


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
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clients: dict[str, ClientRecord] = {}

    def Connect(self, clientId: str, name: str, version: str) -> ClientRecord:
        now = time.time()
        record = ClientRecord(clientId, name, version, connectedAt=now, lastSeen=now)
        with self._lock:
            self._clients[clientId] = record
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

    def Disconnect(self, record: ClientRecord) -> None:
        """Only removes this connection: a client that reconnected meanwhile keeps its new record."""
        with self._lock:
            if self._clients.get(record.clientId) is record:
                del self._clients[record.clientId]

    def List(self) -> list[dict]:
        with self._lock:
            records = sorted(self._clients.values(), key=lambda record: record.name.lower())
            return [asdict(record) for record in records]

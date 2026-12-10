"""PCs asking to join the manager (routes.Pair). A client asks, gets a 4-digit PIN to show its user, and polls; the
dashboard approves by typing that PIN. Kept in memory: a restart drops every open request and the PC asks again.

Each request has two ids: pollId, the long secret only the asking PC knows (it is how the token gets out), and a
short public id the dashboard names it by. The PIN and the pollId never leave through the dashboard's routes."""

from __future__ import annotations

import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

EXPIRE_SECONDS = 10 * 60
# an answered or expired request waits this long for its PC's next poll, then is forgotten
ANSWER_KEEP_SECONDS = 60
MAX_PER_ADDRESS = 5
MAX_TOTAL = 20
MAX_WRONG_PINS = 3

PENDING = "pending"
APPROVED = "approved"
REJECTED = "rejected"
EXPIRED = "expired"

# what Approve reports
APPROVE_OK = "ok"
APPROVE_WRONG_PIN = "wrong_pin"
APPROVE_LAST_WRONG_PIN = "last_wrong_pin"
APPROVE_UNKNOWN = "unknown"


class TooManyRequests(Exception):
    pass


@dataclass
class PairRequest:
    id: str
    pollId: str
    pin: str
    clientId: str
    name: str
    address: str
    createdAt: float
    state: str = PENDING
    # when it stopped being pending: answered, or its EXPIRE_SECONDS ran out
    closedAt: float = 0.0
    wrongPins: int = 0

    def Public(self) -> dict:
        return {"id": self.id, "name": self.name, "clientId": self.clientId, "createdAt": self.createdAt}


def _NewPin() -> str:
    return f"{secrets.randbelow(10000):04d}"


class PairRequests:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._byPollId: dict[str, PairRequest] = {}

    def _Tidy(self, now: float) -> None:
        """Expires the pending requests whose time ran out and forgets the ones closed for ANSWER_KEEP_SECONDS."""
        for pollId, request in list(self._byPollId.items()):
            if (request.state == PENDING) and ((now - request.createdAt) >= EXPIRE_SECONDS):
                request.state = EXPIRED
                request.closedAt = now
            if (request.state != PENDING) and ((now - request.closedAt) >= ANSWER_KEEP_SECONDS):
                del self._byPollId[pollId]

    def _Pending(self) -> list[PairRequest]:
        return [request for request in self._byPollId.values() if request.state == PENDING]

    def _ByPublicId(self, requestId: str) -> PairRequest | None:
        for request in self._Pending():
            if secrets.compare_digest(request.id.encode(), requestId.encode()):
                return request
        return None

    def Create(self, clientId: str, name: str, address: str) -> PairRequest:
        now = self._clock()
        with self._lock:
            self._Tidy(now)
            # the same PC asking again (its client closed or restarted without cancelling) replaces its open request
            for older in [request for request in self._Pending() if request.clientId == clientId]:
                del self._byPollId[older.pollId]
            pending = self._Pending()
            fromAddress = [request for request in pending if request.address == address]
            if (len(fromAddress) >= MAX_PER_ADDRESS) or (len(pending) >= MAX_TOTAL):
                raise TooManyRequests()
            request = PairRequest(id=secrets.token_hex(8), pollId=secrets.token_urlsafe(32), pin=_NewPin(),
                                  clientId=clientId, name=name, address=address, createdAt=now)
            self._byPollId[request.pollId] = request
            return request

    def PendingList(self) -> list[dict]:
        with self._lock:
            self._Tidy(self._clock())
            return [request.Public() for request in sorted(self._Pending(), key=lambda request: request.createdAt)]

    def Approve(self, requestId: str, pin: str) -> tuple[str, PairRequest | None]:
        """APPROVE_OK, or why not; the MAX_WRONG_PINS-th wrong PIN rejects the request (APPROVE_LAST_WRONG_PIN)."""
        now = self._clock()
        with self._lock:
            self._Tidy(now)
            request = self._ByPublicId(requestId)
            if request is None:
                return APPROVE_UNKNOWN, None
            if secrets.compare_digest(request.pin.encode(), pin.encode()):
                request.state = APPROVED
                request.closedAt = now
                return APPROVE_OK, request
            request.wrongPins += 1
            if request.wrongPins >= MAX_WRONG_PINS:
                request.state = REJECTED
                request.closedAt = now
                return APPROVE_LAST_WRONG_PIN, request
            return APPROVE_WRONG_PIN, request

    def Reject(self, requestId: str) -> PairRequest | None:
        now = self._clock()
        with self._lock:
            self._Tidy(now)
            request = self._ByPublicId(requestId)
            if request is not None:
                request.state = REJECTED
                request.closedAt = now
            return request

    def Withdraw(self, pollId: str) -> bool:
        """The asking PC cancelled: its pending request goes away. False for an unknown or already answered one."""
        with self._lock:
            self._Tidy(self._clock())
            request = self._byPollId.get(pollId)
            if (request is None) or (request.state != PENDING):
                return False
            del self._byPollId[pollId]
            return True

    def Poll(self, pollId: str) -> str | None:
        """The request's state, None for an unknown pollId. Any answer but pending is given once: the request is
        forgotten with it, so the token an approval hands out cannot be fetched twice."""
        with self._lock:
            self._Tidy(self._clock())
            request = self._byPollId.get(pollId)
            if request is None:
                return None
            if request.state != PENDING:
                del self._byPollId[pollId]
            return request.state

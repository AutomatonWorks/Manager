"""Wrong dashboard passwords per client address (Ultra's LoginThrottle): the MAX_FAILURES-th wrong one locks that
address out for COOLDOWN_SECONDS, then it starts afresh. Kept in memory: a restart forgives."""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable

MAX_FAILURES = 10
COOLDOWN_SECONDS = 5 * 60


class LoginThrottle:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._failures: dict[str, int] = {}
        self._lockedUntil: dict[str, float] = {}

    def RetryAfter(self, address: str) -> int:
        """Seconds until the address may try again, 0 to go ahead. A go-ahead counts as an attempt until Succeeded
        clears it, so simultaneous guesses cannot all pass before any is recorded as failed."""
        now = self._clock()
        with self._lock:
            until = self._lockedUntil.get(address)
            if until is not None:
                if now < until:
                    return max(1, math.ceil(until - now))
                del self._lockedUntil[address]
            count = self._failures.get(address, 0) + 1
            if count > MAX_FAILURES:
                self._failures.pop(address, None)
                self._lockedUntil[address] = now + COOLDOWN_SECONDS
                return COOLDOWN_SECONDS
            self._failures[address] = count
            return 0

    def Failed(self, address: str) -> None:
        now = self._clock()
        with self._lock:
            # keeps the map bounded: lockouts that ran out are forgotten
            for other in [other for other, until in self._lockedUntil.items() if now >= until]:
                del self._lockedUntil[other]
            if self._failures.get(address, 0) >= MAX_FAILURES:
                self._failures.pop(address, None)
                self._lockedUntil[address] = now + COOLDOWN_SECONDS

    def Succeeded(self, address: str) -> None:
        with self._lock:
            self._failures.pop(address, None)
            self._lockedUntil.pop(address, None)

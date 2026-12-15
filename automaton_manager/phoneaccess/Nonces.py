"""Short-lived random words that prove who answers: the desktop asks this server for one and looks for it through a
typed-in address (the probe), and the QR code carries one a phone reports by opening it (hello)."""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable

LIFETIME_SECONDS = 15 * 60
MAX_KEPT = 8


class Nonces:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        # nonce -> [created, seen by a phone]
        self._live: dict[str, list] = {}

    def _Prune(self) -> None:
        now = self._clock()
        for nonce in [nonce for nonce, (created, _) in self._live.items() if (now - created) > LIFETIME_SECONDS]:
            del self._live[nonce]
        while len(self._live) > MAX_KEPT:
            del self._live[next(iter(self._live))]

    def New(self) -> str:
        nonce = secrets.token_urlsafe(18)
        self._live[nonce] = [self._clock(), False]
        self._Prune()
        return nonce

    def Known(self, nonce: str) -> bool:
        self._Prune()
        return nonce in self._live

    def MarkSeen(self, nonce: str) -> bool:
        if not self.Known(nonce):
            return False
        self._live[nonce][1] = True
        return True

    def Seen(self, nonce: str) -> bool:
        return self.Known(nonce) and self._live[nonce][1]

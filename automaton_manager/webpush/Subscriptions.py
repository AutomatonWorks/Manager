"""The browsers that asked for pushes, in <data>/push_subscriptions.json: each the browser's own subscription
(endpoint and keys) plus the userId of the session that subscribed. A login reset deletes the file (auth.Reset), so
the browsers of the old login stop getting pushes."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from automaton_manager.shared.AtomicFile import WriteTextAtomic

FILE_NAME = "push_subscriptions.json"

# load-change-save from the route threads and from the sender's pruning on the poller's thread
_lock = threading.Lock()


class SubscriptionStore:
    def __init__(self, dataDir: Path) -> None:
        self.path = dataDir / FILE_NAME

    def _Load(self) -> list[dict]:
        try:
            subscriptions = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return subscriptions if isinstance(subscriptions, list) else []

    def _Save(self, subscriptions: list[dict]) -> None:
        WriteTextAtomic(self.path, json.dumps(subscriptions, indent=2) + "\n")

    def All(self) -> list[dict]:
        with _lock:
            return self._Load()

    def Add(self, subscription: dict, userId: str) -> None:
        """A browser subscribing again (same endpoint) replaces its old entry: its keys may have changed."""
        with _lock:
            endpoint = subscription.get("endpoint")
            kept = [entry for entry in self._Load() if entry.get("endpoint") != endpoint]
            kept.append({**subscription, "userId": userId})
            self._Save(kept)

    def Remove(self, endpoints: set[str]) -> int:
        """Drops these endpoints from the list as it is now (one added while sends were out stays)."""
        with _lock:
            subscriptions = self._Load()
            kept = [entry for entry in subscriptions if entry.get("endpoint") not in endpoints]
            if len(kept) != len(subscriptions):
                self._Save(kept)
            return len(subscriptions) - len(kept)

    def DeleteAll(self) -> None:
        with _lock:
            self.path.unlink(missing_ok=True)

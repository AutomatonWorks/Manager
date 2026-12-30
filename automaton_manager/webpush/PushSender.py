"""Sends a notification to every subscribed browser: encrypted (Encryption), signed (VapidKeys) and posted only to the
push services' own hosts (PushServices). Notify is the one entry point: calendar reminders call it from the calendar
poller, and the HoYoLAB notes poller (phase 5) will call it for its escalations. Synchronous network I/O: callers run
it in a worker thread, never on the event loop.

A subscription the push service calls gone (404, 410), one outside the push services or one with broken keys is
removed; any other failure (rate limit, server error, no network) keeps it for the next push."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from collections.abc import Callable
from enum import Enum
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.asymmetric import ec

from automaton_manager.webpush import Base64Url, Encryption, VapidKeys
from automaton_manager.webpush.PushServices import PushServiceAllowed
from automaton_manager.webpush.Subscriptions import SubscriptionStore

log = logging.getLogger("automaton_manager.webpush")

# (endpoint, body, headers) -> the push service's HTTP status
type PushPost = Callable[[str, bytes, dict[str, str]], int]

SEND_TIMEOUT_SECONDS = 15
# how long a push service holds the message for a sleeping phone (0 would be now or never)
PUSH_TTL_SECONDS = 3600
GONE_STATUSES = (404, 410)


class Outcome(Enum):
    SENT = "sent"
    GONE = "gone"
    FAILED = "failed"


def PostToPushService(endpoint: str, body: bytes, headers: dict[str, str]) -> int:
    request = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=SEND_TIMEOUT_SECONDS) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


class PushSender:
    def __init__(self, dataDir: Path, post: PushPost = PostToPushService) -> None:
        self._dataDir = dataDir
        self._post = post
        self.subscriptions = SubscriptionStore(dataDir)

    def PublicKey(self) -> str:
        return VapidKeys.LoadOrCreate(self._dataDir)["public"]

    def Notify(self, title: str, body: str, tag: str, *, url: str = "/") -> int:
        """Pushes to every subscribed browser; returns how many push services took it."""
        subscriptions = self.subscriptions.All()
        if not subscriptions:
            return 0
        keys = VapidKeys.LoadOrCreate(self._dataDir)
        signer = VapidKeys.PrivateKey(keys)
        payload = json.dumps({"title": title, "body": body, "tag": tag, "url": url}).encode()
        sent = 0
        gone: set[str] = set()
        for subscription in subscriptions:
            outcome = self._SendOne(subscription, payload, signer, keys["public"])
            if outcome is Outcome.SENT:
                sent += 1
            elif outcome is Outcome.GONE:
                gone.add(subscription.get("endpoint", ""))
        if gone:
            log.info("removed %d dead push subscription(s)", self.subscriptions.Remove(gone))
        return sent

    def _SendOne(self, subscription: dict, payload: bytes, signer: ec.EllipticCurvePrivateKey,
                 publicKey: str) -> Outcome:
        endpoint = subscription.get("endpoint", "")
        if not PushServiceAllowed(endpoint):
            return Outcome.GONE
        try:
            browserKeys = subscription["keys"]
            body = Encryption.Encrypt(payload, Base64Url.Decode(browserKeys["p256dh"]),
                                      Base64Url.Decode(browserKeys["auth"]))
        except (KeyError, TypeError, ValueError):
            return Outcome.GONE
        headers = {"TTL": str(PUSH_TTL_SECONDS),
                   # lets FCM wake a dozing Android
                   "Urgency": "high",
                   "Content-Encoding": "aes128gcm",
                   "Content-Type": "application/octet-stream",
                   "Authorization": f"vapid t={VapidKeys.Token(endpoint, signer)}, k={publicKey}"}
        try:
            status = self._post(endpoint, body, headers)
        except Exception as error:
            # the network or the push service, not the subscription's fault: kept for the next push
            log.warning("push send failed (network): %s", error)
            return Outcome.FAILED
        if status in GONE_STATUSES:
            return Outcome.GONE
        if status >= 400:
            log.warning("push send failed: HTTP %d from %s", status, urlsplit(endpoint).hostname)
            return Outcome.FAILED
        return Outcome.SENT

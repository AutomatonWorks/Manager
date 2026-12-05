"""STUN/TURN servers for a WebRTC viewer and the agent it watches (coturn's use-auth-secret scheme): Ultra's
manager/turn.py.

Only handed out when turnHost names a coturn that exists: servers that never answer make both peers wait out their
gathering timeout (~8 s per call) for nothing. Empty turnHost means LAN only, host candidates alone."""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
from collections.abc import Callable

TURN_PORT = 3478
# seconds a generated TURN credential stays valid
TURN_CREDENTIAL_SECONDS = 3600


def TurnCredentials(secret: str, clock: Callable[[], float] = time.time) -> tuple[str, str]:
    """Time-limited username/credential: the username is the expiry as a unix timestamp, the credential
    HMAC-SHA1(secret, username). coturn checks both against the same shared secret."""
    username = str(int(clock()) + TURN_CREDENTIAL_SECONDS)
    mac = hmac.new(secret.encode(), username.encode(), hashlib.sha1).digest()
    return username, base64.b64encode(mac).decode()


def IceServers(turnHost: str, turnSecret: str, clock: Callable[[], float] = time.time) -> list[dict]:
    if (turnHost == "") or (turnSecret == ""):
        return []
    username, credential = TurnCredentials(turnSecret, clock)
    return [
        {"urls": f"stun:{turnHost}:{TURN_PORT}"},
        {"urls": [f"turn:{turnHost}:{TURN_PORT}?transport=udp", f"turn:{turnHost}:{TURN_PORT}?transport=tcp"],
         "username": username, "credential": credential},
    ]

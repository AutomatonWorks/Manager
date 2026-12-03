"""URL-safe base64 without padding: how browsers hand over subscription keys and how VAPID keys and tokens travel."""

from __future__ import annotations

import base64


def Encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def Decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + ("=" * (-len(text) % 4)))

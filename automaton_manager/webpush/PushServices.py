"""The only hosts a push is ever posted to. A subscription's endpoint comes from the browser, so without this check
the manager would POST to whatever address a dashboard session handed it."""

from __future__ import annotations

from urllib.parse import urlsplit

# FCM (Chrome, Brave, Opera, Android), Mozilla (Firefox), WNS (Edge), Apple (Safari)
PUSH_SERVICE_HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com", "notify.windows.com",
                      "push.apple.com")


def PushServiceAllowed(endpoint: str) -> bool:
    parts = urlsplit(endpoint)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https":
        return False
    return any((host == allowed) or host.endswith(f".{allowed}") for allowed in PUSH_SERVICE_HOSTS)

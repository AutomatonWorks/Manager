"""The only hosts a push is ever posted to. A subscription's endpoint comes from the browser, so without this check
the manager would POST to whatever address a dashboard session handed it."""

from __future__ import annotations

from urllib.parse import urlsplit

# FCM (Chrome, Brave, Opera, Android), Mozilla (Firefox), WNS (Edge), Apple (Safari)
PUSH_SERVICE_HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com", "notify.windows.com",
                      "push.apple.com")

APPLE_HOST = "push.apple.com"


def PushServiceAllowed(endpoint: str) -> bool:
    parts = urlsplit(endpoint)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https":
        return False
    return any(_IsUnder(host, allowed) for allowed in PUSH_SERVICE_HOSTS)


def SilentPushAllowed(endpoint: str) -> bool:
    """False for Apple: Safari cancels a subscription after a few pushes that show nothing."""
    return not _IsUnder((urlsplit(endpoint).hostname or "").lower(), APPLE_HOST)


def _IsUnder(host: str, domain: str) -> bool:
    return (host == domain) or host.endswith(f".{domain}")

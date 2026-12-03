"""Where an agent may send its token: wss:// anywhere, plain ws:// only to this same PC (the standalone manager)."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit

LOCAL_NAMES = {"localhost"}


def _IsLoopback(host: str) -> bool:
    if host in LOCAL_NAMES:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def AgentUrlProblem(url: str) -> str:
    """Empty when the agent may dial the URL, else why not."""
    parts = urlsplit(url)
    if parts.scheme == "wss":
        return ""
    if (parts.scheme == "ws") and _IsLoopback(parts.hostname or ""):
        return ""
    if parts.scheme == "ws":
        return "the manager address must start with wss:// (TLS); plain ws:// is only for this same PC"
    return "the manager address must be a wss:// URL, like wss://manager.example/ws/agent"

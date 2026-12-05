"""The run timeouts, one pair for every PC, set in the dashboard's Settings > General, kept in server.json and sent
with every run the manager tells an agent to start (the order's "timeouts").

  {"launchTimeout": <s>, "stallTimeout": <s>}   whole seconds, 0..MAX_SECONDS; stallTimeout 0 turns the watchdog off

The manager and the agent check them the same way: both read untrusted input (a request body, a backup, an order).
"""

from __future__ import annotations

DEFAULT_LAUNCH_TIMEOUT = 1800
DEFAULT_STALL_TIMEOUT = 600
MAX_SECONDS = 86400
FIELDS = ("launchTimeout", "stallTimeout")


class BadTimeouts(ValueError):
    pass


def Defaults() -> dict[str, int]:
    return {"launchTimeout": DEFAULT_LAUNCH_TIMEOUT, "stallTimeout": DEFAULT_STALL_TIMEOUT}


def _Seconds(raw: dict, key: str) -> int:
    value = raw[key]
    if (not isinstance(value, int)) or isinstance(value, bool) or (value < 0) or (value > MAX_SECONDS):
        raise BadTimeouts(f"{key} must be a whole number of seconds from 0 to {MAX_SECONDS}")
    return value


def Check(raw: object, base: dict[str, int]) -> dict[str, int]:
    """`base` with the fields `raw` sets, each checked; raises BadTimeouts with the reason. Unknown keys are refused,
    so a typo never reads as saved."""
    if not isinstance(raw, dict):
        raise BadTimeouts("timeouts must be an object")
    unknown = [key for key in raw if key not in FIELDS]
    if unknown:
        raise BadTimeouts(f"unknown timeout field(s): {', '.join(unknown)}")
    return {key: (_Seconds(raw, key) if (key in raw) else base[key]) for key in FIELDS}

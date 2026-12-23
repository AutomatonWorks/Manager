"""Local automaton slots, independent of HoYoLAB monitoring and preset-only legacy steps."""

import re


def Target(raw: dict, launch: bool) -> str | None:
    if "account" not in raw:
        return None
    account = raw["account"]
    if not launch or not isinstance(account, str) or not re.fullmatch("0|[1-9][0-9]?", account):
        raise ValueError("A targeted launch needs an account slot from 0 to 99")
    if "preset" in raw:
        preset = raw["preset"]
        if not isinstance(preset, dict) or (preset.get("account") != account):
            raise ValueError("Preset and launch accounts must match")
    return account

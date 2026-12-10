"""A stage pick: a few named whole numbers whose meaning is the game's own (ZZZ: typeId, stageId, amount, espresso).

The dashboard sends it with a macro run; the automaton checks it again with the same limits (commons
RemoteProtocol.CheckPick), so these must stay in step with it.
"""

from __future__ import annotations

import re

KEY_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9]{0,31}")
MAX_KEYS = 8
LIMIT = 1_000_000


class BadPick(ValueError):
    pass


def Check(value: object) -> dict[str, int]:
    """The pick as a plain dict, or BadPick when it is not 1 to 8 named ints within the limit."""
    if (not isinstance(value, dict)) or (not (1 <= len(value) <= MAX_KEYS)):
        raise BadPick("pick must be an object of 1 to 8 whole numbers")
    for key, number in value.items():
        if (not isinstance(key, str)) or (not KEY_PATTERN.fullmatch(key)):
            raise BadPick(f"pick key {key!r} is not a name")
        # bool is an int to Python, never a number here
        if (not isinstance(number, int)) or isinstance(number, bool) or (abs(number) > LIMIT):
            raise BadPick(f"pick value for {key} must be a whole number within {LIMIT}")
    return dict(value)


def ToArgument(pick: dict[str, int]) -> str:
    """The command line form after --remote-pick: typeId=3,stageId=12"""
    return ",".join(f"{key}={number}" for key, number in Check(pick).items())

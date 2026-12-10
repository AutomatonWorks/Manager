"""The value a calendar item stores as its icon: an Iconify name "prefix:icon-name", or "emoji:1f600" for a Unicode
emoji written as its code points. Anything else is dropped rather than stored, so it can go straight into markup."""

from __future__ import annotations

import re

EMOJI_PREFIX = "emoji"

ICON_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*:[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_CODEPOINT = 0x10FFFF
MAX_CODEPOINT_DIGITS = 6


def _ValidCodepoints(body: str) -> bool:
    """"1f600" or "1f469-200d-1f467": every part a real Unicode code point."""
    try:
        return all((len(part) <= MAX_CODEPOINT_DIGITS) and (int(part, 16) <= MAX_CODEPOINT) for part in body.split("-"))
    except ValueError:
        return False


def CleanIcon(name: object) -> str:
    """The stored form of a picked icon, or "" when it is not a valid one."""
    text = str(name or "").strip().lower()
    if not ICON_RE.match(text):
        return ""
    prefix, body = text.split(":", 1)
    if (prefix == EMOJI_PREFIX) and not _ValidCodepoints(body):
        return ""
    return text

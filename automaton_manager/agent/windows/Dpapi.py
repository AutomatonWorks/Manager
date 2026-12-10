"""Windows' DPAPI for the current user: what one Windows user seals on a PC only that user on that PC can open."""

from __future__ import annotations

import pywintypes
import win32crypt

DESCRIPTION = "Automaton Manager HoYoLAB accounts"


def Protect(plain: bytes) -> bytes:
    return win32crypt.CryptProtectData(plain, DESCRIPTION, None, None, None, 0)


def Unprotect(sealed: bytes) -> bytes:
    """ValueError when the data is not this user's (copied from another PC or account) or is damaged."""
    try:
        return win32crypt.CryptUnprotectData(sealed, None, None, None, 0)[1]
    except pywintypes.error as error:
        raise ValueError(f"DPAPI could not open it: {error.strerror}") from None

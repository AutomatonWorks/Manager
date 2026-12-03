"""The dashboard's users in <data>/auth.json: [{id, email, password}], the password as a salted scrypt hash, never
stored or logged in the clear. One user today (the one setup creates); the list and the ids are there so more can
come later without moving anything."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
from pathlib import Path

from automaton_manager.shared.AtomicFile import WriteTextAtomic

FILE_NAME = "auth.json"
MIN_LENGTH = 8
# scrypt cost: about 50 ms and 16 MB per check
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SALT_BYTES = 16
EMAIL_SHAPE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# hashed for an unknown email, so a wrong email takes as long as a wrong password
_DUMMY_RECORD = {"n": SCRYPT_N, "r": SCRYPT_R, "p": SCRYPT_P, "salt": "00" * SALT_BYTES, "hash": ""}


class BadEmail(ValueError):
    pass


def NormalizedEmail(raw: str) -> str:
    email = raw.strip().lower()
    if not EMAIL_SHAPE.match(email):
        raise BadEmail("that does not look like an email address")
    return email


def _Path(dataDir: Path) -> Path:
    return dataDir / FILE_NAME


def _Users(dataDir: Path) -> list[dict]:
    path = _Path(dataDir)
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get("users", [])


def _Save(dataDir: Path, users: list[dict]) -> None:
    WriteTextAtomic(_Path(dataDir), json.dumps({"users": users}, indent=2) + "\n")


def _Hash(password: str, record: dict) -> str:
    return hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(record["salt"]), n=record["n"], r=record["r"],
                          p=record["p"], maxmem=64 * 1024 * 1024).hex()


def _PasswordRecord(password: str) -> dict:
    record = {"scheme": "scrypt", "n": SCRYPT_N, "r": SCRYPT_R, "p": SCRYPT_P,
              "salt": secrets.token_bytes(SALT_BYTES).hex()}
    record["hash"] = _Hash(password, record)
    return record


def IsSetUp(dataDir: Path) -> bool:
    return len(_Users(dataDir)) > 0


def CreateFirst(dataDir: Path, email: str, password: str) -> str:
    """The setup page's user; the caller makes sure there is none yet. Returns its id."""
    userId = secrets.token_hex(8)
    _Save(dataDir, [{"id": userId, "email": NormalizedEmail(email), "password": _PasswordRecord(password)}])
    return userId


def Authenticate(dataDir: Path, email: str, password: str) -> str | None:
    """The user's id when both match, else None, in the same time either way."""
    try:
        wanted = NormalizedEmail(email)
    except BadEmail:
        wanted = ""
    user = next((user for user in _Users(dataDir) if user["email"] == wanted), None)
    record = user["password"] if (user is not None) else _DUMMY_RECORD
    matches = hmac.compare_digest(_Hash(password, record), record["hash"])
    return user["id"] if ((user is not None) and matches) else None


def CheckPassword(dataDir: Path, userId: str, password: str) -> bool:
    user = next((user for user in _Users(dataDir) if user["id"] == userId), None)
    record = user["password"] if (user is not None) else _DUMMY_RECORD
    return hmac.compare_digest(_Hash(password, record), record["hash"]) and (user is not None)


def SetPassword(dataDir: Path, userId: str, password: str) -> None:
    users = _Users(dataDir)
    for user in users:
        if user["id"] == userId:
            user["password"] = _PasswordRecord(password)
    _Save(dataDir, users)


def EmailOf(dataDir: Path, userId: str) -> str | None:
    return next((user["email"] for user in _Users(dataDir) if user["id"] == userId), None)


def Clear(dataDir: Path) -> None:
    _Path(dataDir).unlink(missing_ok=True)

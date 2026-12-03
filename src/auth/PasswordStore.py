"""The dashboard password in <data>/auth.json, as a salted scrypt hash. Never stored or logged in the clear."""

from __future__ import annotations

import hashlib
import hmac
import json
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


def _Path(dataDir: Path) -> Path:
    return dataDir / FILE_NAME


def _Hash(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, maxmem=64 * 1024 * 1024)


def _Record(dataDir: Path) -> dict | None:
    path = _Path(dataDir)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8")).get("password")


def IsSet(dataDir: Path) -> bool:
    return _Record(dataDir) is not None


def Set(dataDir: Path, password: str) -> None:
    salt = secrets.token_bytes(SALT_BYTES)
    record = {"scheme": "scrypt", "n": SCRYPT_N, "r": SCRYPT_R, "p": SCRYPT_P, "salt": salt.hex(),
              "hash": _Hash(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P).hex()}
    WriteTextAtomic(_Path(dataDir), json.dumps({"password": record}, indent=2) + "\n")


def Verify(dataDir: Path, password: str) -> bool:
    record = _Record(dataDir)
    if record is None:
        return False
    supplied = _Hash(password, bytes.fromhex(record["salt"]), record["n"], record["r"], record["p"])
    return hmac.compare_digest(supplied.hex(), record["hash"])


def Clear(dataDir: Path) -> None:
    _Path(dataDir).unlink(missing_ok=True)

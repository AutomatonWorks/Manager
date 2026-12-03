"""Credentials the manager keeps for others (HoYoLAB cookies and tokens, from phase 5), encrypted on disk with AES-GCM.

The key is a random file beside the data (<data>/secret.key, owner-only), so the manager can use the credentials
unattended after a restart. That stops a leak of the encrypted file alone (a backup, a copy, a log); someone who can
read the whole data folder can still decrypt. A reset of the dashboard login wipes them (see Reset).
"""

from __future__ import annotations

import json
import os
import secrets
import threading
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SECRETS_FILE = "secrets.bin"
KEY_FILE = "secret.key"
NONCE_BYTES = 12

_lock = threading.Lock()


class SecretsUnreadable(Exception):
    """The encrypted file exists but its key is missing or wrong: refused, never silently replaced."""


class SecretStore:
    def __init__(self, dataDir: Path) -> None:
        self._dataDir = dataDir
        self._secretsPath = dataDir / SECRETS_FILE
        self._keyPath = dataDir / KEY_FILE

    def _Key(self, create: bool) -> bytes | None:
        if self._keyPath.is_file():
            return self._keyPath.read_bytes()
        if not create:
            return None
        self._dataDir.mkdir(parents=True, exist_ok=True)
        key = AESGCM.generate_key(bit_length=256)
        # created owner-only rather than chmod-ed after, so it is never readable by others even briefly
        handle = os.open(self._keyPath, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(handle, "wb") as file:
            file.write(key)
        return key

    def _ReadAll(self) -> dict:
        if not self._secretsPath.is_file():
            return {}
        key = self._Key(create=False)
        if key is None:
            raise SecretsUnreadable(f"{self._secretsPath} exists but {self._keyPath} is missing")
        blob = self._secretsPath.read_bytes()
        try:
            plain = AESGCM(key).decrypt(blob[:NONCE_BYTES], blob[NONCE_BYTES:], None)
        except InvalidTag as error:
            raise SecretsUnreadable(f"{self._secretsPath} does not open with {self._keyPath}") from error
        return json.loads(plain.decode("utf-8"))

    def _WriteAll(self, values: dict) -> None:
        key = self._Key(create=True)
        nonce = secrets.token_bytes(NONCE_BYTES)
        blob = nonce + AESGCM(key).encrypt(nonce, json.dumps(values).encode("utf-8"), None)
        temp = self._secretsPath.with_suffix(".tmp")
        temp.write_bytes(blob)
        os.replace(temp, self._secretsPath)

    def Get(self, name: str) -> object | None:
        with _lock:
            return self._ReadAll().get(name)

    def Set(self, name: str, value: object) -> None:
        with _lock:
            values = self._ReadAll()
            values[name] = value
            self._WriteAll(values)

    def Wipe(self) -> None:
        """Forgets every secret and the key with them."""
        with _lock:
            self._secretsPath.unlink(missing_ok=True)
            self._keyPath.unlink(missing_ok=True)

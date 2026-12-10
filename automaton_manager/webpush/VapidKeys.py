"""The manager's VAPID identity (RFC 8292): a P-256 key pair in <data>/vapid.json, owner-only, made on first use and
kept across login resets (a new pair would silently end every browser's subscription), and the signed token each
push carries."""

from __future__ import annotations

import json
import os
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

from automaton_manager.webpush import Base64Url

FILE_NAME = "vapid.json"
# some push services refuse a request without a contact; required by the VAPID spec
CLAIMS_SUBJECT = "mailto:admin@localhost"
# push services refuse tokens valid for more than 24 h
TOKEN_SECONDS = 12 * 3600

_lock = threading.Lock()


def LoadOrCreate(dataDir: Path) -> dict:
    """{private, public}, both URL-safe base64: `public` is what a browser subscribes with, `private` signs."""
    path = dataDir / FILE_NAME
    with _lock:
        # only a missing or corrupt file makes a new pair: any other read error (locked, failing disk) would
        # overwrite good keys and end every subscription
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            pass
        return _Create(path)


def _Create(path: Path) -> dict:
    key = ec.generate_private_key(ec.SECP256R1())
    private = key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption())
    public = key.public_key().public_bytes(serialization.Encoding.X962,
                                           serialization.PublicFormat.UncompressedPoint)
    keys = {"private": Base64Url.Encode(private), "public": Base64Url.Encode(public)}
    path.parent.mkdir(parents=True, exist_ok=True)
    # created owner-only rather than chmod-ed after, and renamed into place whole: a half-written file would read as
    # corrupt and make yet another pair
    temp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    handle = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as file:
        file.write(json.dumps(keys))
    os.replace(temp, path)
    return keys


def PrivateKey(keys: dict) -> ec.EllipticCurvePrivateKey:
    key = serialization.load_der_private_key(Base64Url.Decode(keys["private"]), password=None)
    if not isinstance(key, ec.EllipticCurvePrivateKey):
        raise TypeError(f"{FILE_NAME} does not hold an EC key")
    return key


def Token(endpoint: str, key: ec.EllipticCurvePrivateKey) -> str:
    """An ES256 JWT for the push service's origin."""
    parts = urlsplit(endpoint)
    header = Base64Url.Encode(json.dumps({"typ": "JWT", "alg": "ES256"}).encode())
    claims = Base64Url.Encode(json.dumps({"aud": f"{parts.scheme}://{parts.netloc}",
                                          "exp": int(time.time()) + TOKEN_SECONDS,
                                          "sub": CLAIMS_SUBJECT}).encode())
    signed = f"{header}.{claims}".encode()
    r, s = decode_dss_signature(key.sign(signed, ec.ECDSA(hashes.SHA256())))
    return f"{header}.{claims}.{Base64Url.Encode(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"

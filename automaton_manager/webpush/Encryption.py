"""RFC 8291 message encryption (aes128gcm) on top of cryptography's primitives, no pywebpush or http_ece."""

from __future__ import annotations

import os
import struct

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

RECORD_SIZE = 4096
SALT_BYTES = 16
# the delimiter of the last (and only) record, with no padding after it
LAST_RECORD = b"\x02"


def _Hkdf(length: int, salt: bytes, info: bytes, secret: bytes) -> bytes:
    return HKDF(hashes.SHA256(), length, salt=salt, info=info).derive(secret)


def Encrypt(plaintext: bytes, subscriberPublic: bytes, authSecret: bytes) -> bytes:
    """One aes128gcm record for the browser holding `subscriberPublic` and `authSecret`. The server key and the salt
    are fresh for every message."""
    serverKey = ec.generate_private_key(ec.SECP256R1())
    salt = os.urandom(SALT_BYTES)
    serverPublic = serverKey.public_key().public_bytes(serialization.Encoding.X962,
                                                       serialization.PublicFormat.UncompressedPoint)
    subscriberPoint = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), subscriberPublic)
    shared = serverKey.exchange(ec.ECDH(), subscriberPoint)
    ikm = _Hkdf(32, authSecret, b"WebPush: info\x00" + subscriberPublic + serverPublic, shared)
    cek = _Hkdf(16, salt, b"Content-Encoding: aes128gcm\x00", ikm)
    nonce = _Hkdf(12, salt, b"Content-Encoding: nonce\x00", ikm)
    ciphertext = AESGCM(cek).encrypt(nonce, plaintext + LAST_RECORD, None)
    header = salt + struct.pack("!IB", RECORD_SIZE, len(serverPublic)) + serverPublic
    return header + ciphertext

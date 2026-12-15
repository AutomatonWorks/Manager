"""The signed requests of ACME (RFC 8555 section 6.2): JWS with ES256 over the account's P-256 key, the key's JWK and
its thumbprint (RFC 7638), and the DNS-01 TXT value made from them."""

from __future__ import annotations

import hashlib
import json

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

from automaton_manager.webpush import Base64Url

COORDINATE_BYTES = 32


def Jwk(key: ec.EllipticCurvePrivateKey) -> dict[str, str]:
    numbers = key.public_key().public_numbers()
    return {"crv": "P-256", "kty": "EC",
            "x": Base64Url.Encode(numbers.x.to_bytes(COORDINATE_BYTES, "big")),
            "y": Base64Url.Encode(numbers.y.to_bytes(COORDINATE_BYTES, "big"))}


def Thumbprint(key: ec.EllipticCurvePrivateKey) -> str:
    # RFC 7638: the required members only, sorted, no whitespace
    canonical = json.dumps(Jwk(key), sort_keys=True, separators=(",", ":")).encode("ascii")
    return Base64Url.Encode(hashlib.sha256(canonical).digest())


def DnsTxtValue(token: str, key: ec.EllipticCurvePrivateKey) -> str:
    """What _acme-challenge.<name> must hold for a dns-01 challenge (RFC 8555 section 8.4)."""
    keyAuthorization = f"{token}.{Thumbprint(key)}"
    return Base64Url.Encode(hashlib.sha256(keyAuthorization.encode("ascii")).digest())


def Sign(key: ec.EllipticCurvePrivateKey, url: str, nonce: str, payload: object | None, kid: str) -> bytes:
    """The flattened JWS body. payload None is a POST-as-GET (empty payload); kid "" puts the JWK in the header,
    which only newAccount takes."""
    protected: dict[str, object] = {"alg": "ES256", "nonce": nonce, "url": url}
    if kid:
        protected["kid"] = kid
    else:
        protected["jwk"] = Jwk(key)
    protectedPart = Base64Url.Encode(json.dumps(protected).encode("utf-8"))
    payloadPart = "" if (payload is None) else Base64Url.Encode(json.dumps(payload).encode("utf-8"))
    r, s = decode_dss_signature(key.sign(f"{protectedPart}.{payloadPart}".encode("ascii"),
                                         ec.ECDSA(hashes.SHA256())))
    signature = r.to_bytes(COORDINATE_BYTES, "big") + s.to_bytes(COORDINATE_BYTES, "big")
    return json.dumps({"protected": protectedPart, "payload": payloadPart,
                       "signature": Base64Url.Encode(signature)}).encode("utf-8")

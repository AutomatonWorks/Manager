"""The files of phone access under <data>/phone_access/: the ACME account key (kept, so renewals reuse the account),
the served certificate chain and its key. Keys are written owner-only."""

from __future__ import annotations

import datetime
import os
import secrets
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

FOLDER = "phone_access"
ACCOUNT_KEY = "account.key"
CERT_FILE = "cert.pem"
CERT_KEY = "cert.key"


def Folder(dataDir: Path) -> Path:
    return dataDir / FOLDER


def NewKey() -> ec.EllipticCurvePrivateKey:
    return ec.generate_private_key(ec.SECP256R1())


def KeyPem(key: ec.EllipticCurvePrivateKey) -> bytes:
    return key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption())


def WritePrivate(path: Path, data: bytes) -> None:
    """Created owner-only rather than chmod-ed after, then renamed into place whole."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    handle = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(handle, "wb") as file:
        file.write(data)
    os.replace(temp, path)


def AccountKey(dataDir: Path) -> ec.EllipticCurvePrivateKey:
    path = Folder(dataDir) / ACCOUNT_KEY
    if path.is_file():
        key = serialization.load_pem_private_key(path.read_bytes(), password=None)
        if isinstance(key, ec.EllipticCurvePrivateKey):
            return key
    key = NewKey()
    WritePrivate(path, KeyPem(key))
    return key


def Csr(name: str, key: ec.EllipticCurvePrivateKey) -> bytes:
    builder = x509.CertificateSigningRequestBuilder().subject_name(
        x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)]))
    builder = builder.add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
    return builder.sign(key, hashes.SHA256()).public_bytes(serialization.Encoding.DER)


def Expires(chainPem: bytes) -> datetime.datetime:
    return x509.load_pem_x509_certificate(chainPem).not_valid_after_utc


def CertPaths(folder: Path) -> tuple[Path, Path]:
    return folder / CERT_FILE, folder / CERT_KEY


def SaveCert(folder: Path, chainPem: bytes, keyPem: bytes) -> tuple[Path, Path]:
    certPath, keyPath = CertPaths(folder)
    WritePrivate(keyPath, keyPem)
    WritePrivate(certPath, chainPem)
    return certPath, keyPath


def HasCert(folder: Path) -> bool:
    certPath, keyPath = CertPaths(folder)
    return certPath.is_file() and keyPath.is_file()


def DeleteCert(folder: Path) -> None:
    for path in CertPaths(folder):
        path.unlink(missing_ok=True)

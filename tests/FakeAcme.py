"""A stand-in for Let's Encrypt and the public DNS, answering phone access's HttpSend in memory. It checks what the
real one checks: every JWS signature against the account key, each nonce used once, the dns-01 TXT value against
the key authorization (computed here on its own, from RFC 8555), and the CSR's name. It issues certificates from its
own CA. Invented hosts only."""

from __future__ import annotations

import base64
import datetime
import hashlib
import json
import secrets
from urllib.parse import parse_qs, urlsplit

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.x509.oid import NameOID

from automaton_manager.phoneaccess.HttpCall import HttpReply, Unreachable

ACME = "https://acme.test"
DIRECTORY_URL = f"{ACME}/directory"
DOH_HOST = "cloudflare-dns.com"


def B64Decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + ("=" * (-len(text) % 4)))


def B64Encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def ExpectedTxt(token: str, jwk: dict) -> str:
    canonical = json.dumps({key: jwk[key] for key in ("crv", "kty", "x", "y")}, sort_keys=True,
                           separators=(",", ":")).encode()
    thumbprint = B64Encode(hashlib.sha256(canonical).digest())
    return B64Encode(hashlib.sha256(f"{token}.{thumbprint}".encode()).digest())


def _PublicKey(jwk: dict) -> ec.EllipticCurvePublicKey:
    numbers = ec.EllipticCurvePublicNumbers(int.from_bytes(B64Decode(jwk["x"]), "big"),
                                            int.from_bytes(B64Decode(jwk["y"]), "big"), ec.SECP256R1())
    return numbers.public_key()


def _Json(status: int, body: object, headers: dict[str, str] | None = None) -> HttpReply:
    return HttpReply(status, json.dumps(body).encode(), {"content-type": "application/json", **(headers or {})})


def _Problem(status: int, kind: str, detail: str) -> HttpReply:
    return _Json(status, {"type": f"urn:ietf:params:acme:error:{kind}", "detail": detail})


class FakeCa:
    def __init__(self) -> None:
        self.key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Invented Test CA")])
        now = datetime.datetime.now(datetime.UTC)
        self.cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                     .public_key(self.key.public_key()).serial_number(x509.random_serial_number())
                     .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=400))
                     .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
                     .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False,
                                                  key_encipherment=False, data_encipherment=False, key_agreement=False,
                                                  key_cert_sign=True, crl_sign=True, encipher_only=False,
                                                  decipher_only=False), critical=True)
                     .add_extension(x509.SubjectKeyIdentifier.from_public_key(self.key.public_key()), critical=False)
                     .sign(self.key, hashes.SHA256()))
        self.pem = self.cert.public_bytes(serialization.Encoding.PEM)

    def Issue(self, csr: x509.CertificateSigningRequest, name: str, days: int) -> bytes:
        now = datetime.datetime.now(datetime.UTC)
        cert = (x509.CertificateBuilder().subject_name(csr.subject).issuer_name(self.cert.subject)
                .public_key(csr.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - datetime.timedelta(hours=1)).not_valid_after(now + datetime.timedelta(days=days))
                .add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(self.key.public_key()),
                               critical=False)
                .sign(self.key, hashes.SHA256()))
        return cert.public_bytes(serialization.Encoding.PEM) + self.pem


class FakeAcme:
    def __init__(self) -> None:
        self.ca = FakeCa()
        # fqdn -> TXT values public DNS answers; the fake providers write here
        self.dns: dict[str, list[str]] = {}
        self.certDays = 90
        self.refuseOrders = False
        self.unreachable = False
        self.txtHidden = False
        # one badNonce answer before the next signed request goes through, as a real server may do
        self.staleNonceOnce = False
        self.orders = 0
        self.issued: list[bytes] = []
        self.checkedTxt: list[str] = []
        self._nonces: set[str] = set()
        self._accounts: dict[str, dict] = {}
        self._token = ""
        self._name = ""
        self._answered = False
        self._authorized = False
        self._certificate = b""

    def __call__(self, method: str, url: str, body: bytes | None, headers: dict[str, str]) -> HttpReply:
        parts = urlsplit(url)
        if parts.hostname == DOH_HOST:
            return self._Doh(parts.query, headers)
        if self.unreachable:
            raise Unreachable("acme.test: connection refused")
        if url == DIRECTORY_URL:
            return _Json(200, {key: f"{ACME}/{key}" for key in ("newNonce", "newAccount", "newOrder")})
        if url == f"{ACME}/newNonce":
            return HttpReply(200, b"", {"replay-nonce": self._NewNonce()})
        assert method == "POST", f"{method} {url}"
        assert headers.get("Content-Type") == "application/jose+json"
        return self._Signed(url, json.loads(body or b"{}"))

    def _NewNonce(self) -> str:
        nonce = secrets.token_urlsafe(12)
        self._nonces.add(nonce)
        return nonce

    def _Doh(self, query: str, headers: dict[str, str]) -> HttpReply:
        assert headers.get("accept") == "application/dns-json"
        fqdn = parse_qs(query)["name"][0]
        values = [] if self.txtHidden else self.dns.get(fqdn, [])
        return _Json(200, {"Status": 0, "Answer": [{"name": fqdn, "type": 16, "data": f'"{value}"'}
                                                   for value in values]})

    def _Verify(self, url: str, jws: dict) -> tuple[dict, dict | None, str]:
        protected = json.loads(B64Decode(jws["protected"]))
        assert protected["alg"] == "ES256"
        assert protected["url"] == url
        if "jwk" in protected:
            jwk = protected["jwk"]
            assert url == f"{ACME}/newAccount", "only newAccount may carry the JWK"
        else:
            jwk = self._accounts[protected["kid"]]
        signature = B64Decode(jws["signature"])
        assert len(signature) == 64
        der = encode_dss_signature(int.from_bytes(signature[:32], "big"), int.from_bytes(signature[32:], "big"))
        try:
            _PublicKey(jwk).verify(der, f"{jws['protected']}.{jws['payload']}".encode(), ec.ECDSA(hashes.SHA256()))
        except InvalidSignature as error:
            raise AssertionError(f"bad JWS signature on {url}") from error
        payload = json.loads(B64Decode(jws["payload"])) if jws["payload"] else None
        return jwk, payload, protected["nonce"]

    def _Signed(self, url: str, jws: dict) -> HttpReply:
        jwk, payload, nonce = self._Verify(url, jws)
        if self.staleNonceOnce:
            self.staleNonceOnce = False
            reply = _Problem(400, "badNonce", "stale")
            reply.headers["replay-nonce"] = self._NewNonce()
            return reply
        assert nonce in self._nonces, "a nonce was used twice or never handed out"
        self._nonces.discard(nonce)
        reply = self._Route(url, jwk, payload)
        reply.headers["replay-nonce"] = self._NewNonce()
        return reply

    def _Route(self, url: str, jwk: dict, payload: dict | None) -> HttpReply:
        path = urlsplit(url).path
        if path == "/newAccount":
            assert payload == {"termsOfServiceAgreed": True}
            accountUrl = f"{ACME}/acct/{len(self._accounts) + 1}"
            self._accounts.setdefault(accountUrl, jwk)
            return _Json(201, {"status": "valid"}, {"location": accountUrl})
        if path == "/newOrder":
            return self._NewOrder(payload)
        if path == "/authz":
            assert payload is None, "an authorization is read with POST-as-GET"
            return _Json(200, self._Authorization())
        if path == "/challenge":
            return self._Answer(jwk, payload)
        if path == "/finalize":
            return self._Finalize(payload)
        if path == "/order":
            return _Json(200, self._Order())
        if path == "/cert":
            assert payload is None
            return HttpReply(200, self._certificate, {"content-type": "application/pem-certificate-chain"})
        return _Problem(404, "malformed", path)

    def _NewOrder(self, payload: dict | None) -> HttpReply:
        self.orders += 1
        if self.refuseOrders:
            return _Problem(403, "rejectedIdentifier", "refused by the test")
        identifiers = (payload or {})["identifiers"]
        assert len(identifiers) == 1 and identifiers[0]["type"] == "dns"
        self._name, self._token = identifiers[0]["value"], secrets.token_urlsafe(16)
        self._answered, self._authorized, self._certificate = False, False, b""
        return _Json(201, self._Order(), {"location": f"{ACME}/order"})

    def _Order(self) -> dict:
        status = "valid" if self._certificate else ("ready" if self._authorized else "pending")
        order = {"status": status, "authorizations": [f"{ACME}/authz"], "finalize": f"{ACME}/finalize"}
        if self._certificate:
            order["certificate"] = f"{ACME}/cert"
        return order

    def _Authorization(self) -> dict:
        status = "valid" if self._authorized else ("invalid" if self._answered else "pending")
        dns = {"type": "dns-01", "url": f"{ACME}/challenge", "token": self._token}
        if status == "invalid":
            dns["error"] = {"detail": "wrong TXT value"}
        return {"status": status, "challenges": [{"type": "http-01", "url": f"{ACME}/other", "token": "unused"}, dns]}

    def _Answer(self, jwk: dict, payload: dict | None) -> HttpReply:
        assert payload == {}
        expected = ExpectedTxt(self._token, jwk)
        published = self.dns.get(f"_acme-challenge.{self._name}", [])
        self.checkedTxt.append(expected)
        self._answered, self._authorized = True, expected in published
        return _Json(200, {"type": "dns-01", "status": "processing"})

    def _Finalize(self, payload: dict | None) -> HttpReply:
        if not self._authorized:
            return _Problem(403, "orderNotReady", "not authorized")
        csr = x509.load_der_x509_csr(B64Decode((payload or {})["csr"]))
        assert csr.is_signature_valid
        names = csr.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(
            x509.DNSName)
        assert names == [self._name]
        self._certificate = self.ca.Issue(csr, self._name, self.certDays)
        self.issued.append(self._certificate)
        return _Json(200, self._Order(), {"location": f"{ACME}/order"})

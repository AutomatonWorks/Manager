"""A certificate for one name from Let's Encrypt (ACME v2, RFC 8555) through the DNS-01 challenge: account, order,
TXT record, challenge, finalize with a fresh P-256 key, download. The TXT goes through the caller's DNS provider and
is removed again whatever happens; with none set, nothing is cleared."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.asymmetric import ec

from automaton_manager.phoneaccess import HttpCall
from automaton_manager.phoneaccess.certificates import AcmeJws, CertFiles
from automaton_manager.phoneaccess.dns.TxtLookup import Sleep
from automaton_manager.phoneaccess.HttpCall import HttpReply, HttpSend, Unreachable
from automaton_manager.webpush import Base64Url

LETS_ENCRYPT = "https://acme-v02.api.letsencrypt.org/directory"
ACME_FAILED = "acmeFailed"
ACME_UNREACHABLE = "acmeUnreachable"
JOSE = {"Content-Type": "application/jose+json"}
POLL_SECONDS = 3
POLL_ATTEMPTS = 40


class AcmeError(Exception):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass
class Issued:
    chainPem: bytes
    keyPem: bytes


@dataclass
class TxtRecord:
    """The DNS side of the challenge: set and clear the name's TXT, and wait until public DNS shows a value."""
    set: Callable[[str], Awaitable[None]]
    clear: Callable[[], Awaitable[None]]
    visible: Callable[[str, str], Awaitable[bool]]


class AcmeClient:
    def __init__(self, accountKey: ec.EllipticCurvePrivateKey, send: HttpSend, sleep: Sleep,
                 directoryUrl: str = LETS_ENCRYPT) -> None:
        self._key = accountKey
        self._send = send
        self._sleep = sleep
        self._directoryUrl = directoryUrl
        self._directory: dict = {}
        self._nonce = ""
        self._kid = ""

    async def _Http(self, method: str, url: str, body: bytes | None = None,
                    headers: dict[str, str] | None = None) -> HttpReply:
        try:
            reply = await HttpCall.Call(self._send, method, url, body, headers)
        except Unreachable as error:
            raise AcmeError(ACME_UNREACHABLE, str(error)) from error
        if reply.headers.get("replay-nonce"):
            self._nonce = reply.headers["replay-nonce"]
        return reply

    async def _Post(self, url: str, payload: object | None) -> HttpReply:
        """Signed POST; one retry on badNonce, which the server answers with a fresh nonce."""
        reply = HttpReply(0)
        for _ in range(2):
            if self._nonce == "":
                await self._Http("HEAD", self._directory["newNonce"])
            nonce, self._nonce = self._nonce, ""
            reply = await self._Http("POST", url, AcmeJws.Sign(self._key, url, nonce, payload, self._kid), JOSE)
            problem = reply.Json()
            if (reply.status < 400) or not (isinstance(problem, dict) and
                                            str(problem.get("type", "")).endswith(":badNonce")):
                break
        if reply.status >= 400:
            problem = reply.Json()
            detail = problem.get("detail", "") if isinstance(problem, dict) else reply.Text()[:200]
            raise AcmeError(ACME_FAILED, f"{urlsplit(url).path}: {reply.status} {detail}")
        return reply

    async def _Start(self) -> None:
        reply = await self._Http("GET", self._directoryUrl)
        directory = reply.Json()
        if (reply.status != 200) or (not isinstance(directory, dict)) or ("newOrder" not in directory):
            raise AcmeError(ACME_UNREACHABLE, f"directory answered {reply.status}")
        self._directory = directory
        reply = await self._Post(directory["newAccount"], {"termsOfServiceAgreed": True})
        self._kid = reply.headers.get("location", "")
        if self._kid == "":
            raise AcmeError(ACME_FAILED, "newAccount gave no account URL")

    async def _PollStatus(self, url: str, waiting: tuple[str, ...]) -> dict:
        for attempt in range(POLL_ATTEMPTS):
            if attempt > 0:
                await self._sleep(POLL_SECONDS)
            body = (await self._Post(url, None)).Json()
            if not isinstance(body, dict):
                raise AcmeError(ACME_FAILED, "unreadable status")
            if body.get("status") not in waiting:
                return body
        raise AcmeError(ACME_FAILED, f"still {waiting[0]} after {POLL_ATTEMPTS} checks")

    async def _Authorize(self, name: str, authorizationUrl: str, txt: TxtRecord) -> None:
        authorization = (await self._Post(authorizationUrl, None)).Json()
        if not isinstance(authorization, dict):
            raise AcmeError(ACME_FAILED, "unreadable authorization")
        if authorization.get("status") == "valid":
            return
        challenge = next((each for each in authorization.get("challenges", []) if each.get("type") == "dns-01"), None)
        if challenge is None:
            raise AcmeError(ACME_FAILED, "no dns-01 challenge offered")
        value = AcmeJws.DnsTxtValue(challenge["token"], self._key)
        try:
            await txt.set(value)
            if not await txt.visible(f"_acme-challenge.{name}", value):
                raise AcmeError(ACME_FAILED, "the TXT record never showed on public DNS")
            await self._Post(challenge["url"], {})
            result = await self._PollStatus(authorizationUrl, ("pending", "processing"))
        finally:
            await txt.clear()
        if result.get("status") != "valid":
            raise AcmeError(ACME_FAILED, f"challenge {result.get('status')}: {_ChallengeError(result)}")

    async def Issue(self, name: str, txt: TxtRecord) -> Issued:
        await self._Start()
        reply = await self._Post(self._directory["newOrder"], {"identifiers": [{"type": "dns", "value": name}]})
        order, orderUrl = reply.Json(), reply.headers.get("location", "")
        if (not isinstance(order, dict)) or (orderUrl == ""):
            raise AcmeError(ACME_FAILED, "newOrder gave no order")
        for authorizationUrl in order.get("authorizations", []):
            await self._Authorize(name, authorizationUrl, txt)
        certKey = CertFiles.NewKey()
        await self._Post(order["finalize"], {"csr": Base64Url.Encode(CertFiles.Csr(name, certKey))})
        order = await self._PollStatus(orderUrl, ("pending", "ready", "processing"))
        if (order.get("status") != "valid") or (not order.get("certificate")):
            raise AcmeError(ACME_FAILED, f"order {order.get('status')}")
        chain = (await self._Post(order["certificate"], None)).body
        return Issued(chain, CertFiles.KeyPem(certKey))


def _ChallengeError(authorization: dict) -> str:
    for challenge in authorization.get("challenges", []):
        error = challenge.get("error")
        if isinstance(error, dict):
            return str(error.get("detail", ""))
    return ""

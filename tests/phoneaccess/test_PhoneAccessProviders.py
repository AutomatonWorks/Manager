"""The DDNS providers' requests as their APIs document them, and how each answer maps to a setup code. A recording
fake stands in for the network. Invented names and tokens."""

from __future__ import annotations

import asyncio
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from automaton_manager.phoneaccess.dns import Providers
from automaton_manager.phoneaccess.dns.DnsProvider import (
    BAD_TOKEN,
    NAME_NOT_IN_ACCOUNT,
    PROVIDER_ERROR,
    PROVIDER_UNREACHABLE,
    ProviderFailed,
)
from automaton_manager.phoneaccess.HttpCall import HttpReply, Unreachable

TOKEN = "invented-token"
IP = "192.0.2.40"


class _Recorder:
    """Answers by (method, path) from `replies`, 200 "OK" otherwise, and keeps every request."""

    def __init__(self, replies: dict[tuple[str, str], HttpReply] | None = None) -> None:
        self.replies = replies or {}
        self.requests: list[tuple[str, str, object, dict]] = []
        self.down = False

    def __call__(self, method: str, url: str, body: bytes | None, headers: dict[str, str]) -> HttpReply:
        if self.down:
            raise Unreachable("no network")
        self.requests.append((method, url, json.loads(body) if body else None, headers))
        parts = urlsplit(url)
        exact = self.replies.get((method, f"{parts.path}?{parts.query}"))
        return exact or self.replies.get((method, parts.path), HttpReply(200, b"OK"))


def _Json(body: object, status: int = 200) -> HttpReply:
    return HttpReply(status, json.dumps(body).encode())


def _Query(url: str) -> dict:
    return {key: values[0] for key, values in parse_qs(urlsplit(url).query, keep_blank_values=True).items()}


def test_DuckDnsSendsTheSubdomainTokenIpAndTxt():
    send = _Recorder()
    provider = Providers.Build("duckdns", "invented-name.duckdns.org", TOKEN, send)
    asyncio.run(provider.SetAddress(IP))
    asyncio.run(provider.SetTxt("challenge-value", IP))
    asyncio.run(provider.ClearTxt())
    queries = [_Query(url) for _, url, _, _ in send.requests]
    assert all(url.startswith("https://www.duckdns.org/update?") for _, url, _, _ in send.requests)
    assert queries == [{"domains": "invented-name", "token": TOKEN, "ip": IP},
                       {"domains": "invented-name", "token": TOKEN, "txt": "challenge-value"},
                       {"domains": "invented-name", "token": TOKEN, "txt": "", "clear": "true"}]


def test_DuckDnsKoIsABadTokenOnTheAccountCheckAndAnErrorAfter():
    send = _Recorder({("GET", "/update"): HttpReply(200, b"KO")})
    provider = Providers.Build("duckdns", "invented-name.duckdns.org", TOKEN, send)
    with pytest.raises(ProviderFailed) as account:
        asyncio.run(provider.CheckAccount())
    with pytest.raises(ProviderFailed) as address:
        asyncio.run(provider.SetAddress(IP))
    assert (account.value.code, address.value.code) == (BAD_TOKEN, PROVIDER_ERROR)
    send.down = True
    with pytest.raises(ProviderFailed) as offline:
        asyncio.run(provider.CheckAccount())
    assert offline.value.code == PROVIDER_UNREACHABLE


def _DynuSend(node: str) -> _Recorder:
    return _Recorder({
        ("GET", "/v2/dns/getroot/home.invented.dynu.net"): _Json({"statusCode": 200, "id": 98765,
                                                                  "domainName": "invented.dynu.net", "node": node}),
        ("GET", "/v2/dns/98765/record"): _Json({"statusCode": 200, "dnsRecords": [
            {"id": 11, "nodeName": f"_acme-challenge.{node}", "recordType": "TXT", "textData": "challenge-value"},
            {"id": 14, "nodeName": f"_acme-challenge.{node}", "recordType": "TXT", "textData": "someone-elses"},
            {"id": 12, "nodeName": node, "recordType": "A"},
            {"id": 13, "nodeName": "other", "recordType": "TXT"}]}),
    })


def test_DynuWorksOnTheRootDomainAndKeepsANodesRecordsUnderIt():
    send = _DynuSend("home")
    provider = Providers.Build("dynu", "home.invented.dynu.net", TOKEN, send)
    asyncio.run(provider.CheckAccount())
    asyncio.run(provider.SetAddress(IP))
    asyncio.run(provider.SetTxt("challenge-value", IP))
    asyncio.run(provider.ClearTxt())
    calls = [(method, urlsplit(url).path, body) for method, url, body, _ in send.requests]
    assert all(headers["API-Key"] == TOKEN for _, _, _, headers in send.requests)
    assert calls == [
        ("GET", "/v2/dns/getroot/home.invented.dynu.net", None),
        ("GET", "/v2/dns/98765/record", None),
        ("POST", "/v2/dns/98765/record/12", {"nodeName": "home", "recordType": "A", "ipv4Address": IP,
                                             "state": True, "ttl": 120}),
        ("POST", "/v2/dns/98765/record", {"nodeName": "_acme-challenge.home", "recordType": "TXT",
                                          "textData": "challenge-value", "state": True, "ttl": 120}),
        ("GET", "/v2/dns/98765/record", None),
        ("DELETE", "/v2/dns/98765/record/11", None)]


def test_DynuMovesTheDomainsOwnAddressWhenTheNameIsTheDomain():
    send = _Recorder({
        ("GET", "/v2/dns/getroot/invented.dynu.net"): _Json({"id": 98765, "domainName": "invented.dynu.net",
                                                             "node": ""}),
        ("GET", "/v2/dns/98765"): _Json({"statusCode": 200, "id": 98765, "name": "invented.dynu.net",
                                         "ipv4Address": "198.51.100.1", "ttl": 90}),
    })
    asyncio.run(Providers.Build("dynu", "invented.dynu.net", TOKEN, send).SetAddress(IP))
    method, url, body, _ = send.requests[-1]
    assert (method, urlsplit(url).path) == ("POST", "/v2/dns/98765")
    assert body == {"id": 98765, "name": "invented.dynu.net", "ipv4Address": IP, "ttl": 90, "ipv4": True}


@pytest.mark.parametrize(("status", "code"), [(401, BAD_TOKEN), (404, NAME_NOT_IN_ACCOUNT), (400, NAME_NOT_IN_ACCOUNT),
                                              (429, PROVIDER_UNREACHABLE),
                                              (502, PROVIDER_UNREACHABLE)])
def test_DynuAccountCheckCodes(status, code):
    send = _Recorder({("GET", "/v2/dns/getroot/home.invented.dynu.net"): _Json({}, status)})
    with pytest.raises(ProviderFailed) as failure:
        asyncio.run(Providers.Build("dynu", "home.invented.dynu.net", TOKEN, send).CheckAccount())
    assert failure.value.code == code


MYADDR_KEY = "invented-key-0123456789-abcdefghij-ABCDEFGHIJ"
BAD_KEY_REPLY = HttpReply(400, b'invalid value for "key"\n')


def test_MyaddrLearnsTheNameFromTheKeyAndKeepsTheKeyOutOfUpdateUrls():
    send = _Recorder({("GET", "/reg"): _Json({"name": "Invented-Name", "registered": 1, "updated": 1,
                                                "expires": 2}),
                      ("POST", "/update"): HttpReply(200, b"OK\n")})
    provider = Providers.Build("myaddr", "", MYADDR_KEY, send)
    assert asyncio.run(provider.CheckAccount()) == "invented-name.myaddr.tools"
    asyncio.run(provider.SetAddress(IP))
    asyncio.run(provider.SetTxt("challenge-value", IP))
    asyncio.run(provider.ClearTxt())
    calls = [(method, url.split("?")[0], body) for method, url, body, _ in send.requests]
    assert calls == [("GET", "https://myaddr.tools/reg", None),
                     ("POST", "https://myaddr.tools/update", {"key": MYADDR_KEY, "ip": IP}),
                     ("POST", "https://myaddr.tools/update", {"key": MYADDR_KEY, "acme_challenge": "challenge-value"})]
    assert _Query(send.requests[0][1]) == {"key": MYADDR_KEY}
    assert not any(method == "DELETE" for method, _, _, _ in send.requests)


@pytest.mark.parametrize(("reply", "code"), [
    (BAD_KEY_REPLY, BAD_TOKEN),
    (HttpReply(429, b"slow down"), PROVIDER_UNREACHABLE),
    (HttpReply(502, b""), PROVIDER_UNREACHABLE),
    (_Json({"registered": 1}), PROVIDER_ERROR),
])
def test_MyaddrAccountCheckCodes(reply, code):
    send = _Recorder({("GET", "/reg"): reply})
    with pytest.raises(ProviderFailed) as failure:
        asyncio.run(Providers.Build("myaddr", "", MYADDR_KEY, send).CheckAccount())
    assert failure.value.code == code


def test_MyaddrRefusingAnUpdateNamesTheKeyOrTheValue():
    send = _Recorder({("POST", "/update"): BAD_KEY_REPLY})
    with pytest.raises(ProviderFailed) as badKey:
        asyncio.run(Providers.Build("myaddr", "", MYADDR_KEY, send).SetAddress(IP))
    send.replies[("POST", "/update")] = HttpReply(400, b'invalid value for "ip"\n')
    with pytest.raises(ProviderFailed) as badIp:
        asyncio.run(Providers.Build("myaddr", "", MYADDR_KEY, send).SetAddress("not-an-ip"))
    assert (badKey.value.code, badIp.value.code) == (BAD_TOKEN, PROVIDER_ERROR)


def test_AnUnknownProviderIsRefused():
    with pytest.raises(Providers.UnknownProvider):
        Providers.Build("noip", "invented.example", TOKEN, _Recorder())

"""myaddr (myaddr.tools): no account, one secret key per name, and the key alone says which name it is (GET /reg).
Updates go to /update with the key and either ip= or acme_challenge=, never both: answered "OK" (200) or an error
text (4xx). A challenge does not touch the address and its TXT expires by itself after two minutes, so nothing
removes it; DELETE on /update would drop the addresses and DELETE on /reg the whole name, so neither is ever sent.
The address has to be sent again at least every 90 days (Upkeep does it at each renewal)."""

from __future__ import annotations

from urllib.parse import urlencode

from automaton_manager.phoneaccess.dns import DnsProvider
from automaton_manager.phoneaccess.dns.DnsProvider import (
    BAD_TOKEN,
    PROVIDER_ERROR,
    PROVIDER_UNREACHABLE,
    TOO_MANY_REQUESTS,
    ProviderFailed,
)
from automaton_manager.phoneaccess.HttpCall import HttpReply, HttpSend

API_URL = "https://myaddr.tools"
# the same name answers under .myaddr.dev and .myaddr.io; .tools is the API's own host
SUFFIX = ".myaddr.tools"


def _Check(reply: HttpReply, refusedCode: str) -> None:
    if (reply.status >= 500) or (reply.status == TOO_MANY_REQUESTS):
        raise ProviderFailed(PROVIDER_UNREACHABLE, f"myaddr answered {reply.status}")
    if reply.status >= 300:
        answer = reply.Text().strip()[:200]
        code = BAD_TOKEN if ('"key"' in answer) else refusedCode
        raise ProviderFailed(code, f"myaddr answered {reply.status} {answer!r}")


class Myaddr:
    def __init__(self, name: str, token: str, send: HttpSend) -> None:
        self._name = name
        self._token = token
        self._send = send

    async def _Update(self, field: str, value: str) -> None:
        # in the body, not the URL: the key is the only thing that guards the name
        reply = await DnsProvider.Request(self._send, "POST", f"{API_URL}/update", {},
                                          {"key": self._token, field: value})
        _Check(reply, PROVIDER_ERROR)

    async def CheckAccount(self) -> str:
        # reading the registration changes nothing; its name is what the key belongs to
        reply = await DnsProvider.Request(self._send, "GET", f"{API_URL}/reg?{urlencode({'key': self._token})}",
                                          {"Accept": "application/json"})
        _Check(reply, BAD_TOKEN)
        body = reply.Json()
        label = body.get("name") if isinstance(body, dict) else None
        if not (isinstance(label, str) and label):
            raise ProviderFailed(PROVIDER_ERROR, "myaddr sent no name for the key")
        return f"{label.lower()}{SUFFIX}"

    async def SetAddress(self, ip: str) -> None:
        await self._Update("ip", ip)

    async def SetTxt(self, value: str, ip: str) -> None:
        await self._Update("acme_challenge", value)

    async def ClearTxt(self) -> None:
        pass

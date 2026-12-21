"""DuckDNS: one update URL for everything, answering "OK" or "KO". A KO cannot tell a wrong token from a name that is
not the account's, so both are badToken. Its TXT record belongs to the whole name: any subname, _acme-challenge
included, answers with it."""

from __future__ import annotations

from urllib.parse import urlencode

from automaton_manager.phoneaccess.dns import DnsProvider
from automaton_manager.phoneaccess.dns.DnsProvider import BAD_TOKEN, PROVIDER_ERROR, ProviderFailed
from automaton_manager.phoneaccess.HttpCall import HttpSend

UPDATE_URL = "https://www.duckdns.org/update"
SUFFIX = ".duckdns.org"


class DuckDns:
    def __init__(self, name: str, token: str, send: HttpSend) -> None:
        self._name = name
        self._subdomain = name.removesuffix(SUFFIX)
        self._token = token
        self._send = send

    async def _Update(self, refusedCode: str, extra: dict[str, str]) -> None:
        query = urlencode({"domains": self._subdomain, "token": self._token, **extra})
        reply = await DnsProvider.Request(self._send, "GET", f"{UPDATE_URL}?{query}", {})
        answer = reply.Text().strip()
        if (reply.status != 200) or (not answer.startswith("OK")):
            raise ProviderFailed(refusedCode, f"DuckDNS answered {reply.status} {answer[:40]!r}")

    async def CheckAccount(self) -> str:
        # clearing the TXT is the one harmless call that still needs the right token and name
        await self._Update(BAD_TOKEN, {"txt": "", "clear": "true"})
        return self._name

    async def SetAddress(self, ip: str) -> None:
        await self._Update(PROVIDER_ERROR, {"ip": ip})

    async def SetTxt(self, value: str, ip: str) -> None:
        await self._Update(PROVIDER_ERROR, {"txt": value})

    async def ClearTxt(self) -> None:
        await self._Update(PROVIDER_ERROR, {"txt": "", "clear": "true"})

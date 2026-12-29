"""Dynu's REST API v2 (https://api.dynu.com/v2, API key in the API-Key header). The name maps to a domain of the
account through /dns/getroot; a name that is the domain itself keeps its address on the domain, a name below it
(node) in an A record of its own."""

from __future__ import annotations

from urllib.parse import quote

from automaton_manager.phoneaccess.dns import DnsProvider
from automaton_manager.phoneaccess.dns.DnsProvider import (
    ACME_SUBNAME,
    NAME_NOT_IN_ACCOUNT,
    PROVIDER_ERROR,
    ProviderFailed,
)
from automaton_manager.phoneaccess.HttpCall import HttpReply, HttpSend

API_URL = "https://api.dynu.com/v2"
RECORD_TTL = 120


class Dynu:
    def __init__(self, name: str, token: str, send: HttpSend) -> None:
        self._name = name
        self._headers = {"API-Key": token, "Accept": "application/json"}
        self._send = send
        self._domainId = 0
        self._node = ""
        self._txtValue = ""

    async def _Call(self, method: str, path: str, payload: object | None = None) -> HttpReply:
        reply = await DnsProvider.Request(self._send, method, f"{API_URL}{path}", self._headers, payload)
        if reply.status >= 300:
            raise DnsProvider.StatusFailure(reply.status, f"Dynu {method} {path.split('/')[1]}: {reply.status}")
        return reply

    async def CheckAccount(self) -> str:
        reply = await DnsProvider.Request(self._send, "GET", f"{API_URL}/dns/getroot/{quote(self._name)}",
                                          self._headers)
        body = reply.Json()
        DnsProvider.CheckAccountStatus(reply.status, "Dynu")
        if (not isinstance(body, dict)) or ("id" not in body):
            raise ProviderFailed(NAME_NOT_IN_ACCOUNT, f"Dynu getroot answered {reply.status}")
        self._domainId = int(body["id"])
        self._node = str(body.get("node") or "")
        return self._name

    async def _Root(self) -> int:
        if self._domainId == 0:
            await self.CheckAccount()
        return self._domainId

    async def _Records(self, domainId: int) -> list[dict]:
        body = (await self._Call("GET", f"/dns/{domainId}/record")).Json()
        records = body.get("dnsRecords") if isinstance(body, dict) else None
        return [record for record in (records or []) if isinstance(record, dict)]

    async def SetAddress(self, ip: str) -> None:
        domainId = await self._Root()
        if self._node == "":
            domain = (await self._Call("GET", f"/dns/{domainId}")).Json()
            if not isinstance(domain, dict):
                raise ProviderFailed(PROVIDER_ERROR, "Dynu sent no domain")
            domain.pop("statusCode", None)
            await self._Call("POST", f"/dns/{domainId}", {**domain, "ipv4Address": ip, "ipv4": True})
            return
        record = {"nodeName": self._node, "recordType": "A", "ipv4Address": ip, "state": True, "ttl": RECORD_TTL}
        for existing in await self._Records(domainId):
            if (existing.get("recordType") == "A") and (existing.get("nodeName") == self._node):
                await self._Call("POST", f"/dns/{domainId}/record/{existing['id']}", record)
                return
        await self._Call("POST", f"/dns/{domainId}/record", record)

    def _TxtNode(self) -> str:
        return f"{ACME_SUBNAME}.{self._node}" if self._node else ACME_SUBNAME

    async def SetTxt(self, value: str, ip: str) -> None:
        domainId = await self._Root()
        self._txtValue = value
        await self._Call("POST", f"/dns/{domainId}/record", {"nodeName": self._TxtNode(), "recordType": "TXT",
                                                             "textData": value, "state": True, "ttl": RECORD_TTL})

    async def ClearTxt(self) -> None:
        # only this run's value: another issuance may be waiting on its own record under the same node
        domainId = await self._Root()
        for record in await self._Records(domainId):
            isOurs = (record.get("nodeName") == self._TxtNode()) and (record.get("textData") == self._txtValue)
            if (record.get("recordType") == "TXT") and isOurs:
                await self._Call("DELETE", f"/dns/{domainId}/record/{record['id']}")

"""What every DDNS provider offers phone access: an account check, the name's IPv4 record and the TXT record the
Let's Encrypt DNS-01 challenge reads at _acme-challenge.<name>. Failures carry the code the setup job reports."""

from __future__ import annotations

from typing import Protocol

from automaton_manager.phoneaccess import HttpCall
from automaton_manager.phoneaccess.HttpCall import HttpReply, HttpSend, Unreachable

BAD_TOKEN = "badToken"
NAME_NOT_IN_ACCOUNT = "nameNotInAccount"
PROVIDER_UNREACHABLE = "providerUnreachable"
PROVIDER_ERROR = "providerError"

ACME_SUBNAME = "_acme-challenge"
TOO_MANY_REQUESTS = 429


class ProviderFailed(Exception):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class DnsProvider(Protocol):
    # returns the full name the credentials belong to: the one given, or for myaddr the one its key holds
    async def CheckAccount(self) -> str: ...

    async def SetAddress(self, ip: str) -> None: ...

    # ip: the address the name points at; a provider whose TXT update also sets the address would need it
    async def SetTxt(self, value: str, ip: str) -> None: ...

    async def ClearTxt(self) -> None: ...


def StatusFailure(status: int, detail: str) -> ProviderFailed:
    """A refused call after the account check passed: the credentials were fine, so it is the provider's."""
    if status in (401, 403):
        return ProviderFailed(BAD_TOKEN, detail)
    return ProviderFailed(PROVIDER_ERROR, detail)


def CheckAccountStatus(status: int, provider: str) -> None:
    """The account check's answer: 401/403 the credentials, another 4xx a name the account does not hold, a 5xx or
    a rate limit (429) a provider not serving now."""
    if status in (401, 403):
        raise ProviderFailed(BAD_TOKEN, f"{provider} refused the credentials ({status})")
    if (status >= 500) or (status == TOO_MANY_REQUESTS):
        raise ProviderFailed(PROVIDER_UNREACHABLE, f"{provider} answered {status}")
    if status >= 300:
        raise ProviderFailed(NAME_NOT_IN_ACCOUNT, f"{provider} does not know the name ({status})")


async def Request(send: HttpSend, method: str, url: str, headers: dict[str, str],
                  payload: object | None = None) -> HttpReply:
    try:
        if payload is None:
            return await HttpCall.Call(send, method, url, None, headers)
        return await HttpCall.CallJson(send, method, url, payload, headers)
    except Unreachable as error:
        raise ProviderFailed(PROVIDER_UNREACHABLE, str(error)) from error

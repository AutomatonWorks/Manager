"""Waits for a TXT record to show on public DNS (Cloudflare's DNS-over-HTTPS JSON API) before Let's Encrypt is told
to look: asked too early, it caches the miss and fails the challenge."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from urllib.parse import urlencode

from automaton_manager.phoneaccess import HttpCall
from automaton_manager.phoneaccess.HttpCall import HttpSend, Unreachable

DOH_URL = "https://cloudflare-dns.com/dns-query"
WAIT_SECONDS = 180
POLL_SECONDS = 5
TXT_TYPE = 16

type Sleep = Callable[[float], Awaitable[None]]


async def TxtValues(send: HttpSend, fqdn: str) -> list[str]:
    url = f"{DOH_URL}?{urlencode({'name': fqdn, 'type': 'TXT'})}"
    reply = await HttpCall.Call(send, "GET", url, None, {"accept": "application/dns-json"})
    body = reply.Json()
    if (reply.status != 200) or (not isinstance(body, dict)):
        return []
    answers = body.get("Answer") or []
    return [str(answer.get("data", "")).strip('"') for answer in answers
            if isinstance(answer, dict) and (answer.get("type") == TXT_TYPE)]


async def WaitForTxt(send: HttpSend, sleep: Sleep, fqdn: str, value: str) -> bool:
    """True once fqdn answers value; False after about WAIT_SECONDS."""
    for attempt in range(WAIT_SECONDS // POLL_SECONDS):
        if attempt > 0:
            await sleep(POLL_SECONDS)
        try:
            if value in await TxtValues(send, fqdn):
                return True
        except Unreachable:
            # the resolver itself is down for a moment: the record may still be fine, so keep asking
            pass
    return False

"""The DDNS providers phone access knows, by the key the wizard sends."""

from __future__ import annotations

from automaton_manager.phoneaccess.dns.DnsProvider import DnsProvider
from automaton_manager.phoneaccess.dns.DuckDns import DuckDns
from automaton_manager.phoneaccess.dns.Dynu import Dynu
from automaton_manager.phoneaccess.HttpCall import HttpSend
from automaton_manager.phoneaccess.Myaddr import Myaddr

PROVIDERS = {"myaddr": Myaddr, "duckdns": DuckDns, "dynu": Dynu}
# the key alone names the name: the wizard sends no name for these, the account check finds it
NAME_FROM_KEY = {"myaddr"}


class UnknownProvider(ValueError):
    pass


def Build(provider: str, name: str, token: str, send: HttpSend) -> DnsProvider:
    if provider not in PROVIDERS:
        raise UnknownProvider(f"unknown provider {provider!r}")
    return PROVIDERS[provider](name, token, send)

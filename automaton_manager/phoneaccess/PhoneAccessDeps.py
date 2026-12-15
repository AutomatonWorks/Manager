"""Everything phone access reaches outside the process, in one place so App.CreateApp can hand tests their fakes:
the network (providers, Let's Encrypt, public DNS), the wait between polls, the LAN address, the clock and where the
HTTPS listener binds."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from automaton_manager.agent.LanAddress import LanIp
from automaton_manager.phoneaccess import Providers
from automaton_manager.phoneaccess.AcmeClient import LETS_ENCRYPT
from automaton_manager.phoneaccess.DnsProvider import DnsProvider
from automaton_manager.phoneaccess.HttpCall import HttpSend, SendRequest
from automaton_manager.phoneaccess.HttpsListener import ALL_INTERFACES, PORTS
from automaton_manager.phoneaccess.TxtLookup import Sleep

# (provider key, name, token, send) -> the provider; raises Providers.UnknownProvider
type ProviderFactory = Callable[[str, str, str, HttpSend], DnsProvider]


@dataclass
class PhoneAccessDeps:
    send: HttpSend = SendRequest
    sleep: Sleep = asyncio.sleep
    lanIp: Callable[[], str] = LanIp
    buildProvider: ProviderFactory = Providers.Build
    directoryUrl: str = LETS_ENCRYPT
    # epoch seconds, for the renewal dates
    clock: Callable[[], float] = time.time
    httpsHost: str = ALL_INTERFACES
    httpsPorts: tuple[int, ...] = field(default=PORTS)

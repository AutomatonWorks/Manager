"""Pings each disconnected client's last known IP (Ultra's registry.py HostProbe), so the dashboard can tell "PC is
off" from "PC is on but the agent isn't running" (after a Wake-on-LAN, before the user has logged in, say). Runs from
the app's lifespan next to the other pollers.
"""

from __future__ import annotations

import asyncio
import logging
import subprocess
import sys
from collections.abc import Callable

from automaton_manager.server.clients.ClientRegistry import ClientRegistry

INTERVAL_SECONDS = 5
PING_TIMEOUT_SECONDS = 3

log = logging.getLogger("automaton_manager.server")

# ip -> whether it answered
type PingHost = Callable[[str], bool]


def Ping(ip: str) -> bool:
    # The count and timeout flags and the "no console window" flag are OS-specific: Windows ping wants -n / -w (ms)
    # plus CREATE_NO_WINDOW, which exists nowhere else; Linux ping wants -c / -W (s) and never opens a window.
    if sys.platform == "win32":
        args = ["ping", "-n", "1", "-w", "1000", ip]
        flags = subprocess.CREATE_NO_WINDOW
    else:
        args = ["ping", "-c", "1", "-W", "1", ip]
        flags = 0
    try:
        result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=PING_TIMEOUT_SECONDS,
                                creationflags=flags, check=False)
    except Exception:
        return False
    if result.returncode != 0:
        return False
    if sys.platform == "win32":
        # exit 0 on "Destination host unreachable" too; only a real reply has TTL=
        return b"TTL=" in result.stdout.upper()
    return True


async def RunHostProbe(registry: ClientRegistry, ping: PingHost) -> None:
    while True:
        # a raise here would end the probe for good
        try:
            for clientId, ip in registry.OfflineWithIp():
                registry.SetHostReachable(clientId, await asyncio.to_thread(ping, ip))
        except Exception as error:
            log.warning("host probe failed: %s", error)
        await asyncio.sleep(INTERVAL_SECONDS)

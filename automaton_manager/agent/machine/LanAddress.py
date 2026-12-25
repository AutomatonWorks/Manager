"""The LAN address the agent reports in its hello: its IPv4, which the manager pings to tell "PC off" from "PC on,
agent not running" (server.HostProbe), and the MAC for Wake-on-LAN (Ultra's client/agent/net.py _mac): the one of the adapter actually
used to reach the LAN, not whichever one uuid.getnode() enumerates first. A PC with VMware, VirtualBox, Hyper-V or a
VPN has virtual adapters, one of which can sort before the real NIC, and WoL at that MAC never wakes the machine.

Found by matching the local IP of the socket that would reach the outside world against each adapter's addresses.
Falls back to uuid.getnode() when nothing lines up (offline, or a single adapter); a MAC set for the client on the
dashboard wins over either.

The IP is reported by the agent because the manager cannot take it from the socket: an agent behind a reverse proxy
shows the proxy as its peer, and the standalone one shows loopback.
"""

from __future__ import annotations

import socket
import sys
import uuid
from collections.abc import Callable

# any routable address: a UDP connect sends nothing, it only picks the route
ROUTE_PROBE = (socket.inet_ntoa(bytes([8, 8, 8, 8])), 80)
MAC_BITS = 48

# [(MAC, [IPv4 addresses])] per adapter
type Adapters = Callable[[], list[tuple[str, list[str]]]]


def LocalIp() -> str:
    """The address this PC reaches the outside world from; OSError when it has no route."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(ROUTE_PROBE)
        return probe.getsockname()[0]


def LanIp(localIp: Callable[[], str] = LocalIp) -> str:
    """The IPv4 of the adapter on the LAN route; "" when this PC has no route."""
    try:
        return localIp()
    except OSError:
        return ""


def SystemAdapters() -> list[tuple[str, list[str]]]:
    # imported here: the Windows modules load iphlpapi, and the Linux agent (the e2e run) has none; it falls back
    if sys.platform != "win32":
        return []
    from automaton_manager.agent.windows import NetAdapters

    return NetAdapters.Adapters()


def SystemTunnels() -> list[str]:
    if sys.platform != "win32":
        return []
    from automaton_manager.agent.windows import NetAdapters

    return NetAdapters.TunnelAddresses()


def IsTunnel(address: str, tunnels: Callable[[], list[str]] = SystemTunnels) -> bool:
    """Whether address belongs to a VPN adapter; False when the adapters cannot be read."""
    try:
        return address in tunnels()
    except OSError:
        return False


def NodeMac(node: int) -> str:
    return ":".join(f"{(node >> shift) & 0xFF:02X}" for shift in range(MAC_BITS - 8, -8, -8))


def LanMac(localIp: Callable[[], str] = LocalIp, adapters: Adapters = SystemAdapters,
           node: Callable[[], int] = uuid.getnode) -> str:
    """"AA:BB:CC:DD:EE:FF"."""
    try:
        address = localIp()
        for mac, addresses in adapters():
            if mac and (address in addresses):
                return mac.upper().replace("-", ":")
    except OSError:
        pass
    return NodeMac(node())

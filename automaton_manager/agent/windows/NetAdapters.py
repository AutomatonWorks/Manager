"""The network adapters of this PC with their MAC and IPv4 addresses, from GetAdaptersAddresses (iphlpapi). Ultra read
the same through psutil.net_if_addrs, which the Manager does not depend on."""

from __future__ import annotations

import ctypes
import socket
from collections.abc import Iterator
from ctypes import wintypes

AF_INET = 2
ERROR_SUCCESS = 0
ERROR_BUFFER_OVERFLOW = 111
FIRST_BUFFER_BYTES = 16 * 1024
# the size it asked for can grow between the two calls (an adapter came up)
MAX_ATTEMPTS = 3
MAX_ADAPTER_ADDRESS_LENGTH = 8
MAC_BYTES = 6
# IANA interface types of VPN adapters: PPP (IKEv2, L2TP), proprietary virtual (Wintun: WireGuard, Windscribe), tunnel
TUNNEL_TYPES = (23, 53, 131)
# OpenVPN's TAP adapter calls itself Ethernet; its generated MACs start like this
TAP_MAC_PREFIX = b"\x00\xff"


class _SocketAddress(ctypes.Structure):
    _fields_ = [("lpSockaddr", ctypes.c_void_p), ("iSockaddrLength", ctypes.c_int)]


class _UnicastAddress(ctypes.Structure):
    pass


_UnicastAddress._fields_ = [("Length", wintypes.ULONG), ("Flags", wintypes.DWORD),
                            ("Next", ctypes.POINTER(_UnicastAddress)), ("Address", _SocketAddress)]


class _AdapterAddresses(ctypes.Structure):
    pass


# only the leading fields this reads; the rest of the real struct is never touched
_AdapterAddresses._fields_ = [
    ("Length", wintypes.ULONG), ("IfIndex", wintypes.DWORD), ("Next", ctypes.POINTER(_AdapterAddresses)),
    ("AdapterName", ctypes.c_char_p), ("FirstUnicastAddress", ctypes.POINTER(_UnicastAddress)),
    ("FirstAnycastAddress", ctypes.c_void_p), ("FirstMulticastAddress", ctypes.c_void_p),
    ("FirstDnsServerAddress", ctypes.c_void_p), ("DnsSuffix", ctypes.c_wchar_p), ("Description", ctypes.c_wchar_p),
    ("FriendlyName", ctypes.c_wchar_p), ("PhysicalAddress", ctypes.c_ubyte * MAX_ADAPTER_ADDRESS_LENGTH),
    ("PhysicalAddressLength", wintypes.ULONG), ("Flags", wintypes.ULONG), ("Mtu", wintypes.ULONG),
    ("IfType", wintypes.ULONG)]


def _Query() -> ctypes.Array:
    getAdapters = ctypes.WinDLL("iphlpapi").GetAdaptersAddresses
    size = wintypes.ULONG(FIRST_BUFFER_BYTES)
    for _attempt in range(MAX_ATTEMPTS):
        buffer = ctypes.create_string_buffer(size.value)
        result = getAdapters(AF_INET, 0, None, buffer, ctypes.byref(size))
        if result == ERROR_SUCCESS:
            return buffer
        if result != ERROR_BUFFER_OVERFLOW:
            break
    raise OSError(f"GetAdaptersAddresses failed ({result})")


def _Ipv4Addresses(adapter: _AdapterAddresses) -> list[str]:
    addresses = []
    unicast = adapter.FirstUnicastAddress
    while unicast:
        sockaddr = unicast.contents.Address.lpSockaddr
        # sockaddr_in: family (2 bytes), port (2 bytes), then the address
        if sockaddr and (ctypes.c_ushort.from_address(sockaddr).value == AF_INET):
            addresses.append(socket.inet_ntoa(ctypes.string_at(sockaddr + 4, 4)))
        unicast = unicast.contents.Next
    return addresses


def _Entries() -> Iterator[_AdapterAddresses]:
    # the entries point into this buffer: it has to outlive the loop over them
    buffer = _Query()
    adapter = ctypes.cast(buffer, ctypes.POINTER(_AdapterAddresses))
    while adapter:
        yield adapter.contents
        adapter = adapter.contents.Next


def Adapters() -> list[tuple[str, list[str]]]:
    """[(MAC "AA:BB:CC:DD:EE:FF", [IPv4 addresses])], one per adapter with a six-byte hardware address."""
    adapters = []
    for entry in _Entries():
        if entry.PhysicalAddressLength == MAC_BYTES:
            mac = ":".join(f"{byte:02X}" for byte in entry.PhysicalAddress[:MAC_BYTES])
            adapters.append((mac, _Ipv4Addresses(entry)))
    return adapters


def IsTunnelAdapter(ifType: int, mac: bytes) -> bool:
    return (ifType in TUNNEL_TYPES) or mac.startswith(TAP_MAC_PREFIX)


def TunnelAddresses() -> list[str]:
    """The IPv4 addresses of the VPN adapters."""
    addresses = []
    for entry in _Entries():
        if IsTunnelAdapter(entry.IfType, bytes(entry.PhysicalAddress[:entry.PhysicalAddressLength])):
            addresses.extend(_Ipv4Addresses(entry))
    return addresses

"""LAN discovery (Ultra's shared/discovery.py): a client broadcasts a UDP probe and the manager answers with the port
its dashboard is reachable on. It only finds the server; it carries no token. Joining it is the PIN pairing.
"""

from __future__ import annotations

import json
import logging
import os
import socket
import threading
from collections.abc import Callable

log = logging.getLogger("automaton_manager.discovery")

# Ultra's is 40421; one up so both can answer on the same host while Ultra is still running
DISCOVERY_PORT = 40422
MAGIC = b"AUTOMATON_MANAGER_DISCOVER_V2"
ROLE = "automaton_manager"
# the port clients reach the dashboard on when it differs from the one the server listens on (a container's
# published port)
PUBLIC_PORT_VARIABLE = "AUTOMATON_MANAGER_PUBLIC_PORT"
ANY_ADDRESS = ""
BROADCAST_ADDRESS = "<broadcast>"


def PublicPort(listenPort: int) -> int:
    fromEnvironment = os.environ.get(PUBLIC_PORT_VARIABLE, "")
    return int(fromEnvironment) if fromEnvironment.isdigit() else listenPort


def StartResponder(port: int) -> Callable[[], None]:
    """Manager side: answers any broadcast probe with this manager's dashboard port, so a client on the same LAN finds
    it without the address being typed in. Runs in a daemon thread until the returned function is called, which
    closes the socket and frees the UDP port."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((ANY_ADDRESS, DISCOVERY_PORT))
    except OSError as error:
        log.warning("discovery responder disabled: could not bind UDP %d: %s", DISCOVERY_PORT, error)
        sock.close()
        return lambda: None
    reply = json.dumps({"role": ROLE, "port": port}).encode("utf-8")

    def Run() -> None:
        log.info("LAN discovery responder listening on UDP %d", DISCOVERY_PORT)
        while True:
            try:
                data, address = sock.recvfrom(1024)
            except OSError:
                return
            if data != MAGIC:
                continue
            try:
                sock.sendto(reply, address)
            except OSError:
                pass

    threading.Thread(target=Run, daemon=True, name="manager-discovery").start()
    # closing also wakes the blocked recvfrom
    return sock.close


def Discover(timeout: float = 3.0) -> str | None:
    """Client side: broadcasts a probe and returns the dashboard address (http://ip:port) of the first manager that
    answers, or None if nothing responded within `timeout`."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(timeout)
    try:
        sock.sendto(MAGIC, (BROADCAST_ADDRESS, DISCOVERY_PORT))
        data, address = sock.recvfrom(1024)
    except OSError:
        return None
    finally:
        sock.close()
    try:
        info = json.loads(data)
    except ValueError:
        return None
    if (not isinstance(info, dict)) or (info.get("role") != ROLE) or (not info.get("port")):
        return None
    return f"http://{address[0]}:{info['port']}"

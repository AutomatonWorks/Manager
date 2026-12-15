"""The checks the wizard runs from this PC: the four of a typed-in address, the port of a remote server, and whether
the network's DNS gives back the address a name points at (routers with DNS rebind protection drop such answers).
Blocking, for worker threads. The address checks return "" when they pass, else the text to show under their row."""

from __future__ import annotations

import ipaddress
import json
import socket
import ssl
import urllib.request
from urllib.parse import quote, urlsplit

from websockets.sync.client import connect

from automaton_manager.desktop.phoneaccess import Strings

TIMEOUT_SECONDS = 6
HTTPS_PORT = 443


def HttpsAddress(text: str) -> str:
    """The typed address as "https://host[:port][/path]/", or "" when it is not an https address."""
    text = text.strip()
    parts = urlsplit(text)
    if (parts.scheme.lower() != "https") or (not parts.hostname) or parts.query or parts.fragment:
        return ""
    return f"https://{parts.netloc}{parts.path.rstrip('/')}/"


def Host(url: str) -> str:
    return urlsplit(url).hostname or url


def _Get(url: str, context: ssl.SSLContext) -> dict:
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS, context=context) as response:
        return json.loads(response.read().decode())


def _Unverified() -> ssl.SSLContext:
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def CheckAnswers(url: str) -> str:
    # the certificate is the next row's business: this one only asks whether anything is there
    try:
        _Get(f"{url}api/health", _Unverified())
    except (OSError, ValueError):
        return Strings.FAIL_ANSWERS.format(host=Host(url))
    return ""


def TrustedContext() -> ssl.SSLContext:
    # the system's trust store (on Windows its certificate store), as a browser on this PC would check
    return ssl.create_default_context()


def TlsProblem(address: str, port: int, serverName: str) -> str:
    """"" when address:port hands out a certificate this PC trusts for `serverName`, else the reason."""
    try:
        with (socket.create_connection((address, port), timeout=TIMEOUT_SECONDS) as raw,
              TrustedContext().wrap_socket(raw, server_hostname=serverName)):
            return ""
    except ssl.SSLCertVerificationError as error:
        return error.verify_message or str(error.reason)
    except ssl.SSLError as error:
        return str(error.reason or error)
    except OSError as error:
        return str(error.strerror or error)


def CheckCertificate(url: str) -> str:
    parts = urlsplit(url)
    host = parts.hostname or ""
    reason = TlsProblem(host, parts.port or HTTPS_PORT, host)
    return Strings.FAIL_CERTIFICATE.format(reason=reason) if reason else ""


def CheckSameServer(url: str, nonce: str) -> str:
    try:
        answer = _Get(f"{url}api/phone-access/probe/{quote(nonce, safe='')}", TrustedContext())
    except (OSError, ValueError):
        answer = {}
    return "" if (answer.get("ok") is True) else Strings.FAIL_SAME_SERVER.format(host=Host(url))


def ProbeSocketUrl(url: str) -> str:
    parts = urlsplit(url)
    return f"wss://{parts.netloc}{parts.path}ws/probe"


def CheckLiveUpdates(url: str) -> str:
    try:
        with connect(ProbeSocketUrl(url), ssl=TrustedContext(), open_timeout=TIMEOUT_SECONDS,
                     close_timeout=1) as probe:
            answer = json.loads(probe.recv(timeout=TIMEOUT_SECONDS))
    except Exception:
        answer = {}
    return "" if (isinstance(answer, dict) and (answer.get("ok") is True)) else Strings.FAIL_LIVE_UPDATES


def PortReachable(ip: str, port: int, name: str) -> bool:
    """The server's HTTPS listener answers at ip:port with a valid certificate for `name`."""
    return TlsProblem(ip, port, name) == ""


def NameResolvesTo(name: str, ip: str) -> bool:
    try:
        answers = socket.getaddrinfo(name, None)
    except OSError:
        return False
    return any(answer[4][0] == ip for answer in answers)


def IsPrivate(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip).is_private
    except ValueError:
        return False


def HostIpv4(host: str) -> str:
    """The IPv4 of a host name or literal; "" when it does not resolve."""
    try:
        return socket.getaddrinfo(host, None, socket.AF_INET)[0][4][0]
    except (OSError, IndexError):
        return ""

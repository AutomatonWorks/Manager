import socket

from automaton_manager.shared import Discovery

LOOPBACK = socket.gethostbyname("localhost")


def test_TheResponderAnswersAProbeWithItsPortAndNoToken() -> None:
    stop = Discovery.StartResponder(8421)
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.settimeout(3)
        probe.sendto(Discovery.MAGIC, (LOOPBACK, Discovery.DISCOVERY_PORT))
        reply, _address = probe.recvfrom(1024)
        probe.close()
    finally:
        stop()
    assert reply == b'{"role": "automaton_manager", "port": 8421}'


def test_ThePublishedPortWinsOverTheListeningOne(monkeypatch) -> None:
    assert Discovery.PublicPort(8420) == 8420
    monkeypatch.setenv(Discovery.PUBLIC_PORT_VARIABLE, "8421")
    assert Discovery.PublicPort(8420) == 8421

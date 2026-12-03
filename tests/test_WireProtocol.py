import json

import pytest

from automaton_manager.shared import WireProtocol


def test_EncodeLeavesOutEmptyParts():
    assert json.loads(WireProtocol.Encode(WireProtocol.HEARTBEAT)) == {"verb": "heartbeat"}


def test_EncodeDecodeRoundTrip():
    raw = WireProtocol.Encode(WireProtocol.HELLO, {"name": "TEST-PC-01"}, requestId=7)
    assert WireProtocol.Decode(raw) == WireProtocol.Message("hello", {"name": "TEST-PC-01"}, 7)


@pytest.mark.parametrize("raw", ["not json", "[1, 2]", '{"data": 1}', '{"verb": 5}'])
def test_DecodeRejectsMalformed(raw):
    with pytest.raises(ValueError):
        WireProtocol.Decode(raw)

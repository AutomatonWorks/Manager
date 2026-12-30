import asyncio

import pytest

from automaton_manager.server.clients import RunAlerts


@pytest.mark.parametrize(("haltedBy", "sent"), [
    ("login_limit", [("Logins blocked, queue stopped on Desk", "Fake: too many requests", "queue:pc1:login_limit")]),
    ("user", []),
    (None, []),
])
def test_OnlyALoginBlockNotifies(haltedBy, sent):
    calls = []
    state = {"state": "idle", "outcome": "halted", "reason": "Fake: too many requests", "haltedBy": haltedBy}
    asyncio.run(RunAlerts.RunEnded(lambda *args: calls.append(args), "pc1", "Desk", state))
    assert calls == sent


def test_APushThatFailsDoesNotReachTheClientsLink():
    def _Fail(*_args):
        raise OSError("no network")

    asyncio.run(RunAlerts.RunEnded(_Fail, "pc1", "Desk", {"haltedBy": "login_limit"}))

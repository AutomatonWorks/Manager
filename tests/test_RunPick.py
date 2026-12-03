"""A stage pick on its way from the agent order to the automaton: the pipe when the app is open, the command line
when it is closed."""

import pytest
from FakeAutomatons import PIPE, FakePlatform, InstallFake

from automaton_manager.agent import AgentOrders
from automaton_manager.agent.LocalAutomatons import LocalAutomatons

PICK = {"typeId": 3, "stageId": 12, "amount": 160, "espresso": 0}


def _Automatons(tmp_path, running):
    exe = InstallFake(tmp_path / "fake")
    platform = FakePlatform(running)
    automatons = LocalAutomatons([{"exe": str(exe)}], platform)
    automatons.Refresh()
    return automatons, platform, exe


def _Order(target, pick=None, kind="macro"):
    order = {"order": "run", "automaton": "Fake-Automaton", "kind": kind, "target": target, "runId": "r1"}
    if pick is not None:
        order["pick"] = pick
    return order


def test_AnOpenAppGetsThePickInItsMacroRequest(tmp_path):
    automatons, platform, _exe = _Automatons(tmp_path, running=True)
    platform.pipeReplies["macro"] = {"ok": True, "runId": "r1"}
    assert AgentOrders.Handle(automatons, _Order("farm", PICK)) == {"ok": True, "runId": "r1"}
    assert platform.calls[-1] == ("pipe", PIPE, {"v": 1, "op": "macro", "id": "farm", "runId": "r1", "pick": PICK})


def test_ARunWithoutAPickSendsNoPickField(tmp_path):
    automatons, platform, _exe = _Automatons(tmp_path, running=True)
    AgentOrders.Handle(automatons, _Order("claim"))
    assert "pick" not in platform.calls[-1][2]


def test_AClosedAppIsStartedWithThePick(tmp_path):
    automatons, platform, exe = _Automatons(tmp_path, running=False)
    reply = AgentOrders.Handle(automatons, _Order("farm", PICK))
    assert reply["started"] is True
    assert platform.calls[-1] == ("start", str(exe), "macro", "farm", "r1", PICK)


def test_ANeedsGuiMacroWithAPickerNeedsThePickWhenClosed(tmp_path):
    automatons, platform, _exe = _Automatons(tmp_path, running=False)
    reply = AgentOrders.Handle(automatons, _Order("farm"))
    assert (reply["error"], reply["detail"]) == ("refused", "Farm needs a stage pick")
    assert not [call for call in platform.calls if call[0] == "start"]


@pytest.mark.parametrize(("target", "kind", "reason"), [
    ("claim", "macro", "takes no stage pick"),
    ("fishing", "macro", "takes no stage pick"),
    ("dailies", "launch", "only a macro takes a stage pick"),
])
def test_APickIsRefusedWhereTheAutomatonTakesNone(tmp_path, target, kind, reason):
    automatons, platform, _exe = _Automatons(tmp_path, running=False)
    reply = AgentOrders.Handle(automatons, _Order(target, PICK, kind))
    assert reply["error"] == "refused"
    assert reason in reply["detail"]
    assert not [call for call in platform.calls if call[0] == "start"]


@pytest.mark.parametrize("pick", [{}, {"typeId": True}, {"typeId": 2_000_000}, "typeId=3", [3]])
def test_ABadPickIsRefusedBeforeAnythingIsAsked(tmp_path, pick):
    automatons, platform, _exe = _Automatons(tmp_path, running=True)
    reply = AgentOrders.Handle(automatons, _Order("farm", pick))
    assert reply["error"] == "refused"
    assert platform.calls == []

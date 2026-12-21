"""An account's locks and the "Run anyway" override on their way between the agent order and the automaton: the pipe
when the app is open, the command line when it is closed."""

import time

from FakeAutomatons import PIPE, FakePlatform, InstallFake, ScriptedAutomaton

from automaton_manager.agent import AgentOrders
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs.RunEngine import RunEngine

LOCKS_REPLY = {"ok": True,
               "locks": [{"id": "HollowZero", "held": True, "ignored": False, "blocks": True, "unlocksAt": 1.0,
                          "count": 1, "countMax": 1}],
               "macros": [{"id": "HollowZero", "lock": "HollowZero", "blocks": True}]}


def _Automatons(tmp_path, running):
    exe = InstallFake(tmp_path / "fake")
    platform = FakePlatform(running)
    automatons = LocalAutomatons([{"exe": str(exe)}], platform)
    automatons.Refresh()
    return automatons, platform, exe


def _Handle(automatons, order):
    return AgentOrders.Handle(automatons, RunEngine(lambda: automatons, pollInterval=0), order)


def _LocksOrder():
    return {"order": "settings", "automaton": "Fake-Automaton", "request": {"op": "locks", "account": "0"}}


def _WaitIdle(engine: RunEngine) -> None:
    deadline = time.monotonic() + 5.0
    while engine.IsRunning():
        assert time.monotonic() < deadline, "the run never ended"
        time.sleep(0.02)


def test_AnOpenAppAnswersTheLocksThroughItsPipe(tmp_path):
    automatons, platform, _exe = _Automatons(tmp_path, running=True)
    platform.pipeReplies["locks"] = LOCKS_REPLY
    assert _Handle(automatons, _LocksOrder()) == LOCKS_REPLY
    assert platform.calls[-1] == ("pipe", PIPE, {"v": 1, "op": "locks", "account": "0"})


def test_AClosedAppAnswersTheLocksThroughItsCli(tmp_path):
    automatons, platform, exe = _Automatons(tmp_path, running=False)
    _Handle(automatons, _LocksOrder())
    assert platform.calls[-1] == ("cli", str(exe), {"v": 1, "op": "locks", "account": "0"})


def test_AnOpenAppGetsIgnoreLocksInItsRunRequest(tmp_path):
    automatons, platform, _exe = _Automatons(tmp_path, running=True)
    automatons.Run("Fake-Automaton", "macro", "claim", "r1", ignoreLocks=True)
    assert platform.calls[-1] == ("pipe", PIPE, {"v": 1, "op": "macro", "id": "claim", "runId": "r1",
                                                 "ignoreLocks": True})


def test_ARunThatKeepsTheLocksSendsNoIgnoreLocksField(tmp_path):
    automatons, platform, _exe = _Automatons(tmp_path, running=True)
    automatons.Run("Fake-Automaton", "launch", "dailies", "r1")
    assert "ignoreLocks" not in platform.calls[-1][2]


def test_AClosedAppIsStartedWithIgnoreLocks(tmp_path):
    automatons, platform, exe = _Automatons(tmp_path, running=False)
    automatons.Run("Fake-Automaton", "launch", "dailies", "r1", ignoreLocks=True)
    assert platform.calls[-1] == ("start", str(exe), "launch", "dailies", "r1", None, "ignoreLocks")


def test_TheRunOrderCarriesIgnoreLocksToTheAutomaton(tmp_path):
    automatons, platform, _exe = _Automatons(tmp_path, running=True)
    ScriptedAutomaton(platform, ["completed"])
    engine = RunEngine(lambda: automatons, pollInterval=0)
    order = {"order": "run", "runId": "r1",
             "steps": [{"automaton": "Fake-Automaton", "kind": "launch", "target": "dailies", "ignoreLocks": True}]}
    assert AgentOrders.Handle(automatons, engine, order)["ok"] is True
    _WaitIdle(engine)
    [launch] = [call[2] for call in platform.calls if (call[0] == "pipe") and (call[2]["op"] == "launch")]
    assert launch["ignoreLocks"] is True


def test_OnlyTheStepThatAsksForItIgnoresTheLocks(tmp_path):
    automatons, platform, _exe = _Automatons(tmp_path, running=True)
    ScriptedAutomaton(platform, ["completed", "completed"])
    engine = RunEngine(lambda: automatons, pollInterval=0)
    steps = [{"automaton": "Fake-Automaton", "kind": "launch", "target": "dailies", "ignoreLocks": True},
             {"automaton": "Fake-Automaton", "kind": "launch", "target": "open_game"}]
    AgentOrders.Handle(automatons, engine, {"order": "run", "runId": "q1", "steps": steps})
    _WaitIdle(engine)
    launches = [call[2] for call in platform.calls if (call[0] == "pipe") and (call[2]["op"] == "launch")]
    assert [launch.get("ignoreLocks") for launch in launches] == [True, None]

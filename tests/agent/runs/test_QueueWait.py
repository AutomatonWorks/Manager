"""A paused run stays at the completed step until its automaton reports a verified resume."""

import threading

import pytest
from FakeAutomatons import FakePlatform, InstallFake, ManifestJson, ScriptedAutomaton, WaitIdle
from fastapi import HTTPException

from automaton_manager.agent import AgentOrders
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs.RunEngine import RunEngine
from automaton_manager.server.clients import CommandDispatch

ALT = {"automaton": "Fake-Automaton", "mode": "dailies", "account": "4", "waitForUser": True}
MAIN = {"automaton": "Fake-Automaton", "mode": "open_game", "account": "0"}


@pytest.mark.parametrize("decision", ["resume", "stop", "closed"])
def test_OnlyAConfirmedResumeCanLaunchMain(tmp_path, decision):
    manifest = ManifestJson()
    manifest["account_modes"] = ["dailies", "open_game"]
    manifest["remote_api"]["ops"].append("queueWait")
    exe = InstallFake(tmp_path, manifest)
    platform = FakePlatform()
    game = ScriptedAutomaton(platform, ["completed", "completed"])
    platform.pipeReplies["accounts"] = {"ok": True, "accounts": [{"id": n, "canLogin": True} for n in ("4", "0")]}
    apps = LocalAutomatons([{"exe": str(exe)}], platform)
    engine = RunEngine(lambda: apps, pollInterval=0)
    waiting = threading.Event()
    resume = threading.Event()

    def Poll(request):
        assert request["nextAccount"] == "0"
        waiting.set()
        return {"ok": True, "ready": resume.is_set()}

    platform.pipeReplies["queueWait"] = Poll
    order = CommandDispatch._RunOrder({"steps": [ALT, MAIN]})
    assert AgentOrders.Handle(apps, engine, order)["ok"]
    try:
        assert waiting.wait(3)
        assert engine.Report()["waitingForUser"]
        assert game.runs == [order["runId"] + "-1"]
        launch = next(call[2] for call in platform.calls if call[0] == "pipe" and call[2]["op"] == "launch")
        assert launch["waitForUser"] is True
        if decision == "stop":
            engine.Stop()
        elif decision == "closed":
            platform.running = False
        else:
            resume.set()
        result = WaitIdle(engine)
        assert result["outcome"] == ("completed" if decision == "resume" else "halted")
        assert len(game.runs) == (2 if decision == "resume" else 1)
        assert game.stops == ([order["runId"] + "-1"] if decision == "stop" else [])
    finally:
        if engine.IsRunning():
            engine.Stop()


def test_AWaitNeedsASuccessorAndLeavesItsGameOpen():
    with pytest.raises(HTTPException):
        CommandDispatch._RunOrder({"steps": [ALT]})
    with pytest.raises(HTTPException):
        CommandDispatch._RunOrder({"steps": [{**ALT, "onFinish": "close"}, MAIN]})
    order = CommandDispatch._RunOrder({"steps": [ALT, {**MAIN, "automaton": "Other-Automaton"}]})
    first, second = AgentOrders._RunSteps(order)
    assert first.waitForUser and (first.onFinish == "none")
    assert not second.waitForUser

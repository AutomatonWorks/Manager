"""The run engine and an account's VPN: switched only while no account is logged in, off again once the alt's game
closes."""

import time

import pytest
from FakeAutomatons import FakePlatform, InstallFake, ManifestJson, ScriptedAutomaton, SetGameExe

from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.machine.AccountVpn import AccountVpn
from automaton_manager.agent.runs.RunEngine import RunEngine
from automaton_manager.agent.runs.RunSteps import RunSettings, RunStep

GAME = "FakeGame.exe"
GAME_PID = 700


class Windscribe:
    def __init__(self) -> None:
        self.connection = "Disconnected"
        self.fails = False
        self.switches = []

    def __call__(self, *args):
        if args == ("status",):
            return 0, f"Connection:  {self.connection}"
        self.switches.append(args)
        if self.fails:
            return 1, "Error"
        self.connection = f"Connected to {args[1]}" if (args[0] == "connect") else "Disconnected"
        return 0, ""


@pytest.fixture
def pc(tmp_path, monkeypatch):
    monkeypatch.setattr("automaton_manager.agent.machine.AccountVpn.CHECK_SECONDS", 0)
    platform = FakePlatform()
    platform.processes[GAME_PID] = GAME
    exe = InstallFake(tmp_path / "fake", {**ManifestJson(), "account_modes": ["dailies"]})
    SetGameExe(exe, f"D:/Games/Fake/{GAME}")
    platform.windscribe = Windscribe()
    platform.engine = RunEngine(lambda: LocalAutomatons([{"exe": str(exe)}], platform), pollInterval=0,
                                vpn=AccountVpn({"Fake-Automaton": {"1": "Prado", "2": "Prado"}}, platform.windscribe,
                                               lambda: True))
    return platform


def _Run(platform, endings: list[str], *accounts: str | None, active: str = "0",
         mode: str = "dailies") -> tuple[ScriptedAutomaton, dict]:
    automaton = ScriptedAutomaton(platform, endings)
    platform.pipeReplies["accounts"] = {"ok": True, "active": active,
                                        "accounts": [{"id": slot, "canLogin": True} for slot in ("0", "1", "2")]}
    steps = [RunStep("Fake-Automaton", "launch", mode, "none", account=account) for account in accounts]
    platform.engine.StartRemote(steps, "abc", RunSettings())
    deadline = time.monotonic() + 5
    while platform.engine.IsRunning():
        assert time.monotonic() < deadline
        time.sleep(0.02)
    return automaton, platform.engine.State()


def test_TheAltsShareTheVpnAndTheMainAccountLogsInWithoutIt(pc):
    _automaton, state = _Run(pc, ["completed"] * 3, "1", "2", "0")
    assert state["outcome"] == "completed"
    assert pc.windscribe.switches == [("connect", "Prado"), ("disconnect",)]


def _WaitForSwitches(pc, count: int) -> None:
    deadline = time.monotonic() + 5
    while (len(pc.windscribe.switches) < count) and (time.monotonic() < deadline):
        time.sleep(0.01)


@pytest.mark.parametrize("ending", ["completed", "error", "halt:user"])
def test_AnAltLeftInTheGameKeepsItsVpnUntilTheGameCloses(pc, monkeypatch, ending):
    monkeypatch.setattr("automaton_manager.agent.machine.AccountVpn.CLOSED_CHECK_SECONDS", 0.01)
    _Run(pc, [ending], "1")
    time.sleep(0.1)
    assert pc.windscribe.switches == [("connect", "Prado")]
    pc.processes.pop(GAME_PID)
    _WaitForSwitches(pc, 2)
    assert pc.windscribe.switches == [("connect", "Prado"), ("disconnect",)]


def test_WithoutItsVpnAnAccountIsNotLoggedIn(pc):
    pc.windscribe.fails = True
    automaton, state = _Run(pc, ["completed"], "1")
    assert automaton.loginAnswer is False
    assert state["outcome"] == "failed"
    assert "the VPN could not connect to Prado" in state["reason"]


def test_AnOpenGameKeepsItsConnectionUntilItAsks(pc):
    _Run(pc, ["completed"], None, active="1", mode="open_game")
    assert pc.windscribe.switches == []


def test_AClosedGameOpensOnTheConnectionOfItsSavedAccount(pc):
    del pc.processes[GAME_PID]
    _Run(pc, ["completed"], "0", active="1")
    assert pc.windscribe.switches == [("connect", "Prado"), ("disconnect",)]


def test_EveryRunButTheLastOfAGameIsToldAnotherOneFollows(pc):
    automaton, state = _Run(pc, ["completed", "error", "completed"], "1", "2", "0")
    assert automaton.followed == ["abc-1", "abc-2"]
    assert len(automaton.runs) == 3
    assert state["outcome"] == "failed"


def test_AnAutomatonOlderThanTheFollowOpRunsAsAlways(pc):
    automaton = ScriptedAutomaton(pc, ["completed"] * 2)
    pc.pipeReplies["follow"] = {"ok": False, "error": "bad_request", "detail": "op"}
    pc.engine.StartRemote([RunStep("Fake-Automaton", "launch", "dailies", "none") for _ in range(2)], "abc", RunSettings())
    deadline = time.monotonic() + 5
    while pc.engine.IsRunning():
        assert time.monotonic() < deadline
        time.sleep(0.02)
    assert pc.engine.State()["outcome"] == "completed"
    assert len(automaton.runs) == 2

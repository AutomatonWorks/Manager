"""Game presence and the game orders through the agent's public interface (LocalAutomatons.Snapshot and
AgentOrders.Handle), on an invented PC: which game is open, stuck or closed, the automaton missing beside an open
game, Start missing automaton and Close game."""

from __future__ import annotations

from configparser import ConfigParser
from unittest.mock import Mock

import pytest
from FakeAutomatons import FakePlatform, FakeWindow, InstallFake, SetGameExe

from automaton_manager.agent import AgentOrders
from automaton_manager.agent.automatons import LocalAutomatons as LocalAutomatonsModule
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs.RunEngine import RunEngine

GAME = "FakeGame.exe"
GAME_PATH = f"D:/Games/Fake/{GAME}"
GAME_PID = 900


@pytest.fixture
def pc(tmp_path):
    exe = InstallFake(tmp_path / "fake")
    SetGameExe(exe, GAME_PATH)
    platform = FakePlatform()
    automatons = LocalAutomatons([{"exe": str(exe)}], platform)
    automatons.Refresh()
    engine = RunEngine(lambda: automatons)
    return automatons, platform, engine, exe


def _Game(automatons: LocalAutomatons) -> tuple[dict, bool]:
    [entry] = automatons.Snapshot()
    return entry["game"], entry["missing"]


def test_EachPollReadsProcessesAndStatusOnceAndOnlyParsesChangedConfigs(pc, monkeypatch):
    automatons, platform, _engine, exe = pc
    platform.processes[GAME_PID] = GAME
    platform.windows.append(FakeWindow(1, "Fake Game", GAME_PID))
    platform.NamesByPid = Mock(wraps=platform.NamesByPid)
    parses = []
    read = ConfigParser.read_file

    def Read(parser, handle):
        parses.append(handle.name)
        return read(parser, handle)

    monkeypatch.setattr(ConfigParser, "read_file", Read)
    for _ in range(2):
        assert _Game(automatons)[1]
    assert len(parses) == 1
    assert platform.NamesByPid.call_count == 2
    assert len([call for call in platform.calls if call[0] == "pipe"]) == 2
    SetGameExe(exe, "D:/Other/NewGame.exe")
    assert _Game(automatons)[0]["image"] == "NewGame.exe"
    assert len(parses) == 2


def test_AGameWithAWindowIsOpenAndItsAutomatonMissing(pc):
    automatons, platform, _engine, _exe = pc
    platform.processes[GAME_PID] = GAME
    platform.windows.append(FakeWindow(1, "Fake Game", GAME_PID))
    assert _Game(automatons) == ({"state": "open", "exe": GAME_PATH, "image": GAME}, True)
    platform.processes[5] = "Fake-Automaton.exe"
    assert _Game(automatons)[1] is False


def test_AnAutomatonRunFromSourceIsNotMissingNorStartedAgain(pc):
    automatons, platform, engine, _exe = pc
    platform.processes[GAME_PID] = GAME
    platform.windows.append(FakeWindow(1, "Fake Game", GAME_PID))
    platform.processes[5] = "pythonw.exe"
    platform.running = True
    assert _Game(automatons)[1] is False
    order = {"order": "startAutomaton", "automaton": "Fake-Automaton"}
    assert AgentOrders.Handle(automatons, engine, order)["detail"] == "Fake-Automaton is already running"
    assert "plain" not in [call[0] for call in platform.calls]


def test_AGameProcessWithoutAWindowIsStuckAndNeverMissing(pc):
    automatons, platform, _engine, _exe = pc
    platform.processes[GAME_PID] = GAME
    assert _Game(automatons) == ({"state": "stuck", "exe": GAME_PATH, "image": GAME}, False)


def test_AnAutomatonWithoutAGameExeWatchesNothing(pc):
    automatons, platform, _engine, exe = pc
    (exe.parent / "Fake-Automaton.conf").unlink()
    platform.processes[GAME_PID] = GAME
    assert _Game(automatons) == ({"state": "closed", "exe": "", "image": ""}, False)


def _NoPlatform():
    raise AssertionError("the Windows platform was loaded")


# the e2e agent on Linux has no automatons and no pywin32: loading the platform there killed the agent
def test_APcWithoutAutomatonsNeverLoadsThePlatform(monkeypatch):
    monkeypatch.setattr(LocalAutomatonsModule, "DefaultPlatform", _NoPlatform)
    automatons = LocalAutomatons([])
    automatons.Refresh()
    assert automatons.Snapshot() == []


def test_StartMissingAutomatonStartsItOnlyBesideAnOpenGame(pc):
    automatons, platform, engine, _exe = pc
    order = {"order": "startAutomaton", "automaton": "Fake-Automaton"}
    assert AgentOrders.Handle(automatons, engine, order)["detail"] == "Fake-Automaton's game isn't open"
    platform.processes[GAME_PID] = GAME
    platform.windows.append(FakeWindow(1, "Fake Game", GAME_PID))
    assert AgentOrders.Handle(automatons, engine, order) == {"ok": True}
    assert [call[0] for call in platform.calls if call[0] == "plain"] == ["plain"]
    assert AgentOrders.Handle(automatons, engine, order)["detail"] == "Fake-Automaton is already running"


def test_CloseGameKillsTheGameAndSaysWhenItCannot(pc):
    automatons, platform, engine, _exe = pc
    order = {"order": "closeGame", "automaton": "Fake-Automaton"}
    platform.processes[GAME_PID] = GAME
    platform.windows.append(FakeWindow(1, "Fake Game", GAME_PID))
    assert AgentOrders.Handle(automatons, engine, order) == {"ok": True, "closed": ["Fake-Automaton"]}
    assert GAME_PID not in platform.processes

    platform.processes[GAME_PID] = GAME
    platform.unkillable.add(GAME_PID)
    reply = AgentOrders.Handle(automatons, engine, order)
    assert (reply["ok"], reply["closed"]) == (False, [])
    assert reply["detail"] == "Fake-Automaton process could not be terminated (try using the task manager or reboot)"

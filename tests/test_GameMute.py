"""The player's game mute (AgentOrders "gameAudio", GameMute) on an invented PC whose volume mixer is FakePlatform's
`mixer`, and the server's game_audio action that carries it."""

from __future__ import annotations

import pytest
from FakeAutomatons import FakePlatform, InstallFake, SetGameExe
from test_Commands import _Command, wired  # noqa: F401 (the fixture)

from automaton_manager.agent import AgentOrders
from automaton_manager.agent.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.RunEngine import RunEngine

GAME = "FakeGame.exe"
GAME_PID = 900
HELPER_PID = 901


@pytest.fixture
def pc(tmp_path):
    exe = InstallFake(tmp_path / "fake")
    SetGameExe(exe, f"D:/Games/Fake/{GAME}")
    platform = FakePlatform()
    automatons = LocalAutomatons([{"exe": str(exe)}], platform)
    automatons.Refresh()
    return automatons, platform, RunEngine(lambda: automatons)


def _Order(pc, **fields) -> dict:
    automatons, _platform, engine = pc
    return AgentOrders.Handle(automatons, engine, {"order": "gameAudio", "automaton": "Fake-Automaton", **fields})


def test_AClosedGameHasNoMuteToShow(pc):
    assert _Order(pc) == {"ok": True, "muted": None}
    assert _Order(pc, mute=True) == {"ok": True, "muted": None}


def test_AGameThatPlayedNoSoundYetHasNoMixerEntry(pc):
    _automatons, platform, _engine = pc
    platform.processes[GAME_PID] = GAME
    assert _Order(pc) == {"ok": True, "muted": None}


def test_MuteAndUnmuteEverySessionOfTheGame(pc):
    _automatons, platform, _engine = pc
    platform.processes.update({GAME_PID: GAME, HELPER_PID: GAME})
    platform.mixer.update({GAME_PID: False, HELPER_PID: False})
    assert _Order(pc) == {"ok": True, "muted": False}
    assert _Order(pc, mute=True) == {"ok": True, "muted": True}
    assert platform.mixer == {GAME_PID: True, HELPER_PID: True}
    assert _Order(pc, mute=False) == {"ok": True, "muted": False}
    assert platform.mixer == {GAME_PID: False, HELPER_PID: False}


def test_TheGameIsMutedOnlyWhenEverySessionIs(pc):
    _automatons, platform, _engine = pc
    platform.processes.update({GAME_PID: GAME, HELPER_PID: GAME})
    platform.mixer.update({GAME_PID: True, HELPER_PID: False})
    assert _Order(pc)["muted"] is False


def test_AMuteThatIsNotTrueOrFalseIsRefused(pc):
    assert _Order(pc, mute="yes") == {"ok": False, "error": "refused", "detail": "mute is not true or false"}


def test_AnUnknownAutomatonFails(pc):
    automatons, _platform, engine = pc
    reply = AgentOrders.Handle(automatons, engine, {"order": "gameAudio", "automaton": "Nope"})
    assert reply == {"ok": False, "error": "failed", "detail": "unknown automaton 'Nope'"}


def test_TheServerCarriesTheMuteToThePc(wired):  # noqa: F811 (the fixture)
    server, _platform = wired
    reply = _Command(server, {"action": "game_audio", "data": {"automaton": "Fake-Automaton", "mute": True}})
    assert reply.json()["result"] == {"ok": True, "muted": None}


@pytest.mark.parametrize("data", [{"mute": True}, {"automaton": "Fake-Automaton", "mute": "on"}])
def test_ABadGameAudioIsA422(wired, data):  # noqa: F811 (the fixture)
    server, _platform = wired
    assert _Command(server, {"action": "game_audio", "data": data}).status_code == 422

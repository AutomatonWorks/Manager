"""A run's games play muted (RunMute): each game process is muted once, as soon as it has an entry in the invented
PC's volume mixer (FakePlatform's `mixer`)."""

from __future__ import annotations

import threading

from FakeAutomatons import FakePlatform, InstallFake, SetGameExe

from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs.RunMute import RunGameImages, RunMute
from automaton_manager.agent.runs.RunSteps import RunStep

GAME = "FakeGame.exe"


def _Mute(platform: FakePlatform) -> RunMute:
    return RunMute(platform, [GAME], threading.Event())


def test_TheRunsGamesAreTheStepsGamesOnce(tmp_path):
    exe = InstallFake(tmp_path / "fake")
    SetGameExe(exe, f"D:/Games/Fake/{GAME}")
    automatons = LocalAutomatons([{"exe": str(exe)}], FakePlatform())
    automatons.Refresh()
    steps = [RunStep("Fake-Automaton", "launch", "dailies", "none"), RunStep("Fake-Automaton", "launch", "open_game", "none"),
             RunStep("Unknown", "launch", "x", "none")]
    assert RunGameImages(automatons, steps) == [GAME]


def test_AGameIsMutedOnceItHasAMixerEntry():
    platform = FakePlatform()
    mute = _Mute(platform)
    platform.processes[900] = GAME
    mute.Check()
    # no sound played yet: nothing to mute, tried again next time
    assert mute.muted == set()
    platform.mixer[900] = False
    mute.Check()
    assert platform.mixer == {900: True}


def test_AGameUnmutedFromThePlayerStaysUnmuted():
    platform = FakePlatform()
    mute = _Mute(platform)
    platform.processes[900] = GAME
    platform.mixer[900] = False
    mute.Check()
    platform.mixer[900] = False
    mute.Check()
    assert platform.mixer == {900: False}


def test_ANewGameProcessIsMutedToo():
    platform = FakePlatform()
    mute = _Mute(platform)
    platform.processes[900] = GAME
    platform.mixer[900] = False
    mute.Check()
    platform.mixer[900] = False
    platform.processes[950] = GAME
    platform.mixer[950] = False
    mute.Check()
    assert platform.mixer == {900: False, 950: True}

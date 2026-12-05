"""The end-report popup muted for a plain ("- don't change -") start, as Ultra's test_show_report: off for the step,
put back once the automaton has exited (it reads show_report after its end screen), never put back when the user had
it off, written back at once on a quit, and the conf edited in place."""

from __future__ import annotations

import time

import pytest
from FakeAutomatons import FakePlatform, FakeWindow, InstallFake, ScriptedAutomaton

from automaton_manager.agent import AutomatonConf, ReportMute
from automaton_manager.agent.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.RunEngine import RunEngine
from automaton_manager.agent.RunSteps import RunSettings, RunStep

GAME = "FakeGame.exe"
GAME_PID = 900
CONF_NAME = "Fake-Automaton.conf"


def _WaitUntil(condition, seconds: float = 5.0) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "never happened"
        time.sleep(0.02)


class Rig:
    def __init__(self, folder, showReport: str | None) -> None:
        self.exe = InstallFake(folder)
        self.conf = folder / CONF_NAME
        lines = ["[General]", f"game_exe=D:/Games/Fake/{GAME}", "launchMode=dailies"]
        if showReport is not None:
            lines.append(f"show_report={showReport}")
        self.conf.write_bytes(("\r\n".join(lines) + "\r\n").encode())
        self.platform = FakePlatform(running=True)
        self.platform.processes[GAME_PID] = GAME
        self.platform.windows.append(FakeWindow(77, "Fake Game", GAME_PID))
        # what the automaton would read for its popup, each time it is asked how the run goes
        self.seen: list[str] = []
        self.platform.pipeReplies["status"] = self._Status
        automatons = LocalAutomatons([{"exe": str(self.exe)}], self.platform)
        self.engine = RunEngine(lambda: automatons, pollInterval=0)

    def _Status(self, _request: dict) -> dict:
        self.seen.append(self.ShowReport())
        lastEnd = {"runId": None, "status": "completed", "action": "", "at": time.time()}
        return {"ok": True, "state": "idle", "run": None, "lastEnd": lastEnd}

    def ShowReport(self) -> str:
        for line in self.conf.read_text(encoding="utf-8").splitlines():
            if line.startswith("show_report="):
                return line.split("=", 1)[1]
        return "(none)"

    def RunPlain(self, steps: int = 1) -> None:
        self.engine.StartRemote([RunStep("Fake-Automaton", "launch", "")] * steps, "abc", True, RunSettings())
        _WaitUntil(lambda: not self.engine.IsRunning())
        assert self.engine.State()["outcome"] == "completed"

    def AutomatonExits(self) -> None:
        for pid in [pid for pid, name in self.platform.processes.items() if name == self.exe.name]:
            del self.platform.processes[pid]


@pytest.fixture(autouse=True)
def QuickRestore(monkeypatch):
    monkeypatch.setattr(ReportMute, "RESTORE_POLL_SECONDS", 0.02)
    yield
    ReportMute.FlushPendingRestores()


def test_MutedDuringThePlainStartAndPutBackOnceTheAutomatonExits(tmp_path):
    rig = Rig(tmp_path / "fake", "1")
    rig.RunPlain()
    assert set(rig.seen) == {"0"}
    # it reads show_report after its end screen: still muted while it lives
    time.sleep(0.1)
    assert rig.ShowReport() == "0"
    rig.AutomatonExits()
    _WaitUntil(lambda: rig.ShowReport() == "1")


def test_AMissingShowReportComesBackAsOn(tmp_path):
    rig = Rig(tmp_path / "fake", None)
    rig.RunPlain()
    assert set(rig.seen) == {"0"}
    rig.AutomatonExits()
    _WaitUntil(lambda: rig.ShowReport() == "1")


def test_AUserWhoHadItOffKeepsItOff(tmp_path):
    rig = Rig(tmp_path / "fake", "0")
    rig.RunPlain()
    rig.AutomatonExits()
    time.sleep(0.1)
    assert rig.ShowReport() == "0"


def test_ARestoreThatTimesOutPutsItBackAnyway(tmp_path, monkeypatch):
    monkeypatch.setattr(ReportMute, "RESTORE_TIMEOUT_SECONDS", 0.1)
    rig = Rig(tmp_path / "fake", "1")
    rig.RunPlain()
    _WaitUntil(lambda: rig.ShowReport() == "1")


def test_AQuitBeforeTheAutomatonExitsPutsItBackAtOnce(tmp_path):
    rig = Rig(tmp_path / "fake", "1")
    rig.RunPlain()
    assert rig.ShowReport() == "0"
    ReportMute.FlushPendingRestores()
    assert rig.ShowReport() == "1"


def test_TheSameAutomatonTwiceInAQueueRestoresTheUsersValue(tmp_path):
    rig = Rig(tmp_path / "fake", "1")
    rig.RunPlain(steps=2)
    # the second step must not take step one's "0" as the value to put back
    assert set(rig.seen) == {"0"}
    rig.AutomatonExits()
    _WaitUntil(lambda: rig.ShowReport() == "1")


def test_ARunStartedByModeLeavesTheConfAlone(tmp_path):
    rig = Rig(tmp_path / "fake", "1")
    before = rig.conf.read_bytes()
    ScriptedAutomaton(rig.platform, ["completed"])
    rig.engine.StartRemote([RunStep("Fake-Automaton", "launch", "dailies")], "abc", True, RunSettings())
    _WaitUntil(lambda: not rig.engine.IsRunning())
    assert rig.conf.read_bytes() == before


def test_TheConfIsEditedInPlace(tmp_path):
    conf = tmp_path / "Fake.conf"
    conf.write_bytes(AutomatonConf.UTF8_BOM + "; mía\r\n[General]\r\nshow_report=1\r\nlang=es\r\n\r\n[Other]\r\nshow_report=1\r\n"
                     .encode())
    AutomatonConf.WriteGeneral(conf, "show_report", "0")
    assert conf.read_bytes() == AutomatonConf.UTF8_BOM + (
        "; mía\r\n[General]\r\nshow_report=0\r\nlang=es\r\n\r\n[Other]\r\nshow_report=1\r\n").encode()


def test_AMissingKeyEndsItsSectionAndAMissingSectionEndsTheFile(tmp_path):
    conf = tmp_path / "Fake.conf"
    conf.write_bytes(b"[General]\nlang=es\n\n[Other]\nx=1\n")
    AutomatonConf.WriteGeneral(conf, "show_report", "1")
    assert conf.read_bytes() == b"[General]\nlang=es\nshow_report=1\n\n[Other]\nx=1\n"
    conf.write_bytes(b"[Other]\nx=1\n")
    AutomatonConf.WriteGeneral(conf, "show_report", "0")
    assert conf.read_bytes() == b"[Other]\nx=1\n[General]\nshow_report=0\n"

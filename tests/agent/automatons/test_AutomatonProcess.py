"""AutomatonProcess argument checks and CLI round trips (with a stand-in for the unelevated start), plus
UnelevatedProcess for real on its unelevated path."""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

if sys.platform != "win32":
    pytest.skip("the automatons are Windows apps", allow_module_level=True)

from automaton_manager.agent.windows import AutomatonProcess, UnelevatedProcess
from automaton_manager.agent.windows.AutomatonProcess import CliError

# python.exe stands in for an automaton's exe wherever only an absolute path to an existing .exe is needed
FAKE_EXE = sys.executable
FAKE_REQUEST = {"op": "set", "values": {"Alpha.Beta": 3}}


class RecordedRun:
    def __init__(self, writeReply: Callable[[Path], None] | None = None) -> None:
        self.writeReply = writeReply
        self.calls: list[tuple[list[str], str, float]] = []

    def __call__(self, args: list[str], cwd: str, timeoutSeconds: float) -> int:
        self.calls.append((args, cwd, timeoutSeconds))
        if self.writeReply is not None:
            self.writeReply(Path(args[3]))
        return 0


def _UseRun(monkeypatch, run: RecordedRun) -> RecordedRun:
    monkeypatch.setattr(UnelevatedProcess, "Run", run)
    return run


def test_SettingsReplyComesBack(monkeypatch) -> None:
    requestsSeen: list[dict] = []

    def Answer(replyFile: Path) -> None:
        requestsSeen.append(json.loads((replyFile.parent / "request.json").read_text(encoding="utf-8")))
        replyFile.write_text(json.dumps({"ok": True, "changed": ["Alpha.Beta"]}), encoding="utf-8")

    run = _UseRun(monkeypatch, RecordedRun(Answer))
    assert AutomatonProcess.RemoteSettingsCli(FAKE_EXE, FAKE_REQUEST, timeoutSeconds=7) == {
        "ok": True, "changed": ["Alpha.Beta"]}
    assert requestsSeen == [FAKE_REQUEST]
    args, cwd, timeoutSeconds = run.calls[0]
    assert args[:2] == [FAKE_EXE, "--remote-settings"]
    assert cwd == str(Path(FAKE_EXE).parent)
    assert timeoutSeconds == 7


def test_SettingsWithoutReplyRaises(monkeypatch) -> None:
    _UseRun(monkeypatch, RecordedRun())
    with pytest.raises(CliError, match="wrote no reply"):
        AutomatonProcess.RemoteSettingsCli(FAKE_EXE, FAKE_REQUEST)


@pytest.mark.parametrize("content", ["{half a reply", "[1, 2]"])
def test_SettingsWithBadReplyRaises(monkeypatch, content: str) -> None:
    _UseRun(monkeypatch, RecordedRun(lambda replyFile: replyFile.write_text(content, encoding="utf-8")))
    with pytest.raises(CliError, match="not (a )?JSON"):
        AutomatonProcess.RemoteSettingsCli(FAKE_EXE, FAKE_REQUEST)


def test_ExportManifestRunsTheExportArgument(monkeypatch) -> None:
    run = _UseRun(monkeypatch, RecordedRun())
    AutomatonProcess.ExportManifest(FAKE_EXE, timeoutSeconds=5)
    assert run.calls == [([FAKE_EXE, "--export-manifest"], str(Path(FAKE_EXE).parent), 5)]


@pytest.mark.parametrize("exe", ["python.exe", str(Path(FAKE_EXE).with_name("missing-automaton.exe")),
                                 str(Path(__file__))])
def test_BadExeIsRefused(monkeypatch, exe: str) -> None:
    _UseRun(monkeypatch, RecordedRun())
    with pytest.raises(ValueError, match=r"existing \.exe"):
        AutomatonProcess.ExportManifest(exe)
    with pytest.raises(ValueError, match=r"existing \.exe"):
        AutomatonProcess.StartRun(exe, "launch", "dailies", "run-1")


def test_StartRunPassesAnArgumentListDetached(monkeypatch) -> None:
    started: list[tuple[list[str], dict]] = []

    class FakePopen:
        pid = 4242

        def __init__(self, args: list[str], **options) -> None:
            started.append((args, options))

    monkeypatch.setattr(subprocess, "Popen", FakePopen)
    assert AutomatonProcess.StartRun(FAKE_EXE, "macro", "Fishing.Pond_2", "20261203-0001") == 4242
    args, options = started[0]
    assert args == [FAKE_EXE, "--remote-macro", "Fishing.Pond_2", "20261203-0001"]
    assert options["cwd"] == str(Path(FAKE_EXE).parent)
    assert options["creationflags"] == (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    assert "shell" not in options


def test_StartRunAppendsThePickAfterTheRunId(monkeypatch) -> None:
    started: list[list[str]] = []

    class FakePopen:
        pid = 7

        def __init__(self, args: list[str], **_options) -> None:
            started.append(args)

    monkeypatch.setattr(subprocess, "Popen", FakePopen)
    pick = {"typeId": 3, "stageId": 12, "amount": 160, "espresso": 0}
    AutomatonProcess.StartRun(FAKE_EXE, "macro", "farm", "run-1", pick)
    assert started == [[FAKE_EXE, "--remote-macro", "farm", "run-1", "--remote-pick",
                        "typeId=3,stageId=12,amount=160,espresso=0"]]


def test_StartRunAppendsIgnoreLocksLast(monkeypatch) -> None:
    started: list[list[str]] = []

    class FakePopen:
        pid = 7

        def __init__(self, args: list[str], **_options) -> None:
            started.append(args)

    monkeypatch.setattr(subprocess, "Popen", FakePopen)
    AutomatonProcess.StartRun(FAKE_EXE, "macro", "farm", "run-1", {"typeId": 3}, ignoreLocks=True)
    AutomatonProcess.StartRun(FAKE_EXE, "launch", "dailies", "run-2", ignoreLocks=True)
    AutomatonProcess.StartRun(FAKE_EXE, "launch", "dailies", "run-3", ignoreLocks=True, account="0", waitForUser=True)
    assert started == [[FAKE_EXE, "--remote-macro", "farm", "run-1", "--remote-pick", "typeId=3",
                        "--remote-ignore-locks"],
                       [FAKE_EXE, "--remote-launch", "dailies", "run-2", "--remote-ignore-locks"],
                       [FAKE_EXE, "--remote-launch", "dailies", "run-3", "--remote-account", "0",
                        "--remote-wait-for-user", "--remote-ignore-locks"]]


@pytest.mark.parametrize(("kind", "pick"), [
    ("launch", {"typeId": 3}),
    ("macro", {}),
    ("macro", {"typeId": "3"}),
])
def test_StartRunRefusesABadPick(kind: str, pick: dict) -> None:
    with pytest.raises(ValueError, match="pick"):
        AutomatonProcess.StartRun(FAKE_EXE, kind, "farm", "run-1", pick)


@pytest.mark.parametrize(("kind", "target", "runId"), [
    ("sweep", "dailies", "run-1"),
    ("launch", "", "run-1"),
    ("launch", "dailies & calc", "run-1"),
    ("launch", "dailies", "run 1"),
    ("launch", "dailies", "x" * 65),
    ("macro", "--export-manifest\n", "run-1"),
])
def test_StartRunRefusesBadArguments(kind: str, target: str, runId: str) -> None:
    with pytest.raises(ValueError, match="invalid|unknown run kind"):
        AutomatonProcess.StartRun(FAKE_EXE, kind, target, runId)


UNELEVATED_ONLY = pytest.mark.skipif(UnelevatedProcess.IsElevated(),
                                     reason="covers the unelevated path; elevated it starts through the shell's token")


@UNELEVATED_ONLY
def test_UnelevatedRunGivesTheExitCode(tmp_path: Path) -> None:
    script = "import pathlib, sys; pathlib.Path('marker.txt').write_text('done'); sys.exit(3)"
    assert UnelevatedProcess.Run([sys.executable, "-c", script], cwd=str(tmp_path), timeoutSeconds=30) == 3
    assert (tmp_path / "marker.txt").read_text() == "done"


@UNELEVATED_ONLY
def test_UnelevatedRunTimesOut(tmp_path: Path) -> None:
    with pytest.raises(TimeoutError):
        UnelevatedProcess.Run([sys.executable, "-c", "import time; time.sleep(30)"], cwd=str(tmp_path),
                              timeoutSeconds=0.5)

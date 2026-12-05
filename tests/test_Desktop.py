"""The desktop client's pieces that need no window: the backend's choices, the log buffer and the daily queue run's
launch. The window is in test_DesktopWindow.py."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import pytest

from automaton_manager.agent.AgentConfig import SERVER, AgentConfig
from automaton_manager.desktop import Elevation, QueueRun, SingleInstance
from automaton_manager.desktop.Backend import Backend, WebUrl
from automaton_manager.desktop.LogBuffer import LogBuffer

WAIT_SECONDS = 5


def test_WebUrlComesFromTheAgentSocket() -> None:
    assert WebUrl("wss://manager.example/ws/agent") == "https://manager.example/"
    assert WebUrl("ws://10.0.0.5:8765/ws/agent") == "http://10.0.0.5:8765/"


def test_ServerModeWithoutTokenReportsTheProblem(tmp_path: Path) -> None:
    config = AgentConfig.Load(tmp_path)
    config.mode = SERVER
    config.managerUrl = "ws://manager.example/ws/agent"
    config.Save(tmp_path)
    backend = Backend(tmp_path)
    backend.Start()
    deadline = time.monotonic() + WAIT_SECONDS
    while (backend.problem == "") and (time.monotonic() < deadline):
        time.sleep(0.05)
    assert backend.IsServing() is False
    backend.Stop()
    assert backend.IsRunning() is False
    assert backend.problem == "Set the server address and the agent token"
    assert backend.IsConnected() is False
    assert backend.DashboardUrl() == "http://manager.example/"


def test_LogBufferKeepsTheLastLines() -> None:
    buffer = LogBuffer(maxLines=2)
    logger = logging.getLogger("test.logbuffer")
    logger.addHandler(buffer)
    logger.setLevel(logging.INFO)
    for number in range(3):
        logger.info("line %d", number)
    logger.removeHandler(buffer)
    lines = buffer.Lines()
    assert buffer.count == 3
    assert [line.rsplit(": ", 1)[1] for line in lines] == ["line 1", "line 2"]


def test_UvicornsEverydayLinesDoNotReadAsErrors() -> None:
    buffer = LogBuffer()
    record = logging.LogRecord("uvicorn.error", logging.INFO, __file__, 1, "Application startup complete.", None,
                               None)
    buffer.handle(record)
    assert buffer.Lines()[0].endswith("[INFO] uvicorn: Application startup complete.")
    assert record.name == "uvicorn.error"



def test_LogBufferHandsOutOnlyTheNewLines() -> None:
    buffer = LogBuffer(maxLines=3)
    logger = logging.getLogger("test.logbuffer.since")
    logger.addHandler(buffer)
    logger.setLevel(logging.INFO)
    logger.info("first")
    lines, shown = buffer.Since(0)
    for number in range(5):
        logger.info("line %d", number)
    fresh, shown = buffer.Since(shown)
    logger.removeHandler(buffer)
    assert [line.rsplit(": ", 1)[1] for line in lines] == ["first"]
    # only the kept ones of the five new lines
    assert [line.rsplit(": ", 1)[1] for line in fresh] == ["line 2", "line 3", "line 4"]
    assert buffer.Since(shown) == ([], 6)


@pytest.fixture
def rig(monkeypatch):
    """What the open window answers to the daily run's RUNQUEUE; never the real control port."""
    replies = {"reply": ""}
    monkeypatch.setattr(SingleInstance, "SendVerb", lambda verb: replies["reply"] if verb == "RUNQUEUE" else "")
    monkeypatch.setattr(Elevation, "IsAdmin", lambda: True)
    return replies


@pytest.mark.parametrize("reply", ["OK", "BUSY"])
def test_TheDailyRunIsLeftToAnOpenWindow(rig, tmp_path: Path, reply, capsys) -> None:
    rig["reply"] = reply
    assert QueueRun.RunQueue(tmp_path, ["run-queue"]) == 0
    assert ("queue run skipped" in capsys.readouterr().err) == (reply == "BUSY")


def test_TheDailyRunWithNoWindowNeedsTheSettings(rig, tmp_path: Path, capsys) -> None:
    assert QueueRun.RunQueue(tmp_path, ["run-queue"]) == 2
    assert "Config not found" in capsys.readouterr().err


def test_TheDailyRunWithNoWindowRunsHereAndFailsWithNothingEnabled(rig, tmp_path: Path) -> None:
    AgentConfig().Save(tmp_path)
    assert QueueRun.RunQueue(tmp_path, ["run-queue"]) == 1

"""The desktop client's pieces that need no window: the backend's choices and the log buffer. The window is in
test_DesktopWindow.py."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from automaton_manager.agent.AgentConfig import SERVER, AgentConfig
from automaton_manager.desktop.Backend import Backend, WebUrl
from automaton_manager.desktop.LogBuffer import LogBuffer
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

WAIT_SECONDS = 5


def test_WebUrlComesFromTheAgentSocket() -> None:
    assert WebUrl("wss://manager.example/ws/agent") == "https://manager.example/"
    assert WebUrl("ws://10.0.0.5:8765/ws/agent") == "http://10.0.0.5:8765/"


def test_ARemotePhoneAccessAddressIsShownInsteadOfThePairedOne(tmp_path: Path) -> None:
    config = AgentConfig.Load(tmp_path)
    config.mode = SERVER
    config.managerUrl = "ws://192.168.2.12:8421/ws/agent"
    config.Save(tmp_path)
    backend = Backend(tmp_path)
    assert backend.DashboardUrl() == "http://192.168.2.12:8421/"
    backend.phoneAccessUrl = "https://myname.duckdns.org/"
    assert backend.DashboardUrl() == "https://myname.duckdns.org/"
    assert backend.RunningServer() is None


def test_ALocalPhoneAccessAddressIsShownInsteadOfLocalhost(tmp_path: Path) -> None:
    backend = Backend(tmp_path)
    assert backend.DashboardUrl().startswith("http://localhost:")
    backend.phoneAccessUrl = "https://myname.duckdns.org/"
    assert backend.DashboardUrl() == "https://myname.duckdns.org/"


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
    buffer.SetShownLevel("INFO")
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
    buffer.SetShownLevel("INFO")
    record = logging.LogRecord("uvicorn.error", logging.INFO, __file__, 1, "Application startup complete.", None,
                               None)
    buffer.handle(record)
    assert buffer.Lines()[0].endswith("[INFO] uvicorn: Application startup complete.")
    assert record.name == "uvicorn.error"


def test_TheLogBoxStartsAtWarningsButKeepsTheMarkedInfoLines() -> None:
    buffer = LogBuffer()
    logger = logging.getLogger("test.logbuffer.level")
    logger.addHandler(buffer)
    logger.setLevel(logging.INFO)
    logger.info("connection open")
    logger.info("Run finished.", extra=SHOWN_IN_WINDOW)
    logger.warning("could not reach the server")
    logger.removeHandler(buffer)
    assert [line.rsplit(": ", 1)[1] for line in buffer.Lines()] == ["Run finished.",
                                                                   "could not reach the server"]


def test_LogBufferHandsOutOnlyTheNewLines() -> None:
    buffer = LogBuffer(maxLines=3)
    buffer.SetShownLevel("INFO")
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

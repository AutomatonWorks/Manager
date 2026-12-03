"""The desktop client's pieces that do not need a tray: the backend's choices, the log buffer and the window
(Qt offscreen)."""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path

import pytest

from automaton_manager.agent.AgentConfig import SERVER, STANDALONE, AgentConfig
from automaton_manager.desktop.Backend import Backend, _WebUrl
from automaton_manager.desktop.LogBuffer import LogBuffer

WAIT_SECONDS = 5


def test_WebUrlComesFromTheAgentSocket() -> None:
    assert _WebUrl("wss://manager.example/ws/agent") == "https://manager.example/"
    assert _WebUrl("ws://10.0.0.5:8765/ws/agent") == "http://10.0.0.5:8765/"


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
    backend.Stop()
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


class FakeBackend:
    def __init__(self, dataDir: Path) -> None:
        self.dataDir = dataDir
        self.problem = ""
        self.restarts = 0

    def Restart(self) -> None:
        self.restarts += 1

    def IsConnected(self) -> bool:
        return True

    def Automatons(self) -> list[dict]:
        return [{"id": "zzz", "manifest": {"app": "ZZZ-Automaton", "appVersion": "3.4.0", "commonsVersion": "2.52.0"},
                 "status": {"state": "idle"}},
                {"id": "gi", "manifest": None, "status": {"problem": "exe not found"}}]


@pytest.fixture
def window(tmp_path: Path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    from automaton_manager.desktop.MainWindow import MainWindow

    app = widgets.QApplication.instance() or widgets.QApplication([])
    shown = MainWindow(FakeBackend(tmp_path), LogBuffer(), lambda: None)
    yield shown
    shown.deleteLater()
    app.processEvents()


def test_WindowShowsTheAutomatonsAndStatus(window) -> None:
    assert window.statusLabel.text() == "Connected to the manager"
    assert window.automatonsLabel.text().splitlines() == ["ZZZ-Automaton 3.4.0 (commons 2.52.0): idle",
                                                          "gi: exe not found"]
    assert window.standaloneOption.isChecked()
    assert not window.urlField.isEnabled()


def test_SavingTheConnectionWritesItAndReconnects(window) -> None:
    window.serverOption.setChecked(True)
    assert window.urlField.isEnabled()
    window.urlField.setText(" wss://manager.example/ws/agent ")
    window.tokenField.setText("invented-token")
    window.SaveConnection()
    saved = AgentConfig.Load(window.backend.dataDir)
    assert (saved.mode, saved.managerUrl, saved.agentToken) == (SERVER, "wss://manager.example/ws/agent",
                                                                "invented-token")
    assert window.backend.restarts == 1
    window.standaloneOption.setChecked(True)
    window.SaveConnection()
    assert AgentConfig.Load(window.backend.dataDir).mode == STANDALONE

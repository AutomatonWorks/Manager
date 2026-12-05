"""The desktop window (Qt offscreen) against a fake backend: the automaton rows and their run options saved to
agent.json, RUN ALL and STOP on the run engine, the game opened without its automaton, the local/remote server toggles
and pairing with a server by PIN (RequestPairing faked)."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

import pytest
from FakeAutomatons import ManifestJson

from automaton_manager.agent import Pairing
from automaton_manager.agent.AgentConfig import SERVER, STANDALONE, AgentConfig
from automaton_manager.desktop.DesktopConfig import DesktopConfig
from automaton_manager.desktop.LogBuffer import LogBuffer

WAIT_SECONDS = 5
FAKE_PIN = "4821"
# invented values: never a real server or token
FAKE_SERVER = "manager.example"
FAKE_LAN_SERVER = "http://lan-manager.example:8421"
FAKE_AGENT_URL = "wss://manager.example/ws/agent"
FAKE_TOKEN = "invented-agent-token"


class FakeEngine:
    """The run engine as the window sees it: what RUN ALL asked for, and a run that ends when the test says so."""

    def __init__(self) -> None:
        self.problems: list[str] = []
        self.started: list[list] = []
        self.running = False
        self.stopEvent = threading.Event()
        self.haltReason = ""

    def IsRunning(self) -> bool:
        return self.running

    def StartLocal(self, steps: list) -> list[str]:
        if self.problems:
            return list(self.problems)
        self.started.append(steps)
        self.stopEvent = threading.Event()
        self.haltReason = ""
        self.running = True
        return []

    def Stop(self) -> None:
        self.stopEvent.set()

    def Finish(self, haltReason: str = "") -> None:
        self.haltReason = haltReason
        self.running = False


class FakeBackend:
    def __init__(self, dataDir: Path) -> None:
        self.dataDir = dataDir
        self.problem = ""
        self.mode = ""
        self.running = False
        self.restarts = 0
        self.reloads = 0
        self.snapshot: list[dict] = []
        self.engine = FakeEngine()
        self.startedAutomatons: list[str] = []
        self.startProblem = ""

    def Start(self) -> None:
        self.mode = AgentConfig.Load(self.dataDir).mode
        self.running = True

    def Stop(self) -> None:
        self.running = False

    def Restart(self) -> None:
        self.restarts += 1
        self.Stop()
        self.Start()

    def IsRunning(self) -> bool:
        return self.running

    def IsServing(self) -> bool:
        return self.running and (self.mode != SERVER)

    def IsConnected(self) -> bool:
        return False

    def Automatons(self) -> list[dict]:
        return list(self.snapshot)

    def DashboardUrl(self) -> str:
        return "http://manager.example/"

    def ReloadAutomatons(self) -> None:
        self.reloads += 1

    @staticmethod
    def PowerCapabilities() -> dict[str, bool]:
        return {"sleep": True, "hibernate": False, "shutdown": True}

    def StartAutomaton(self, name: str) -> str:
        self.startedAutomatons.append(name)
        return self.startProblem


def test_ALocalServerThatDiesSaysWhy(window, monkeypatch) -> None:
    from automaton_manager.desktop.window import Server

    shown = []
    monkeypatch.setattr(Server.QMessageBox, "critical", lambda *args: shown.append(args[2]))
    window.webToggle.click()
    assert window.webToggle.text() == "Stop server"
    window.backend.running = False
    window.backend.problem = "The local server could not start (is the port in use?). The log says why."
    window.Refresh()
    assert shown == [window.backend.problem]
    assert window.webToggle.text() == "Start server"
    assert window.webStatus.text() == "stopped"


@pytest.fixture
def window(tmp_path: Path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    from automaton_manager.desktop import Autostart
    from automaton_manager.desktop.MainWindow import MainWindow

    monkeypatch.setattr(Autostart, "IsEnabled", lambda: False)
    app = widgets.QApplication.instance() or widgets.QApplication([])
    shown = MainWindow(FakeBackend(tmp_path), LogBuffer())
    yield shown
    shown.deleteLater()
    app.processEvents()


def _WaitFor(condition) -> None:
    from PySide6.QtWidgets import QApplication

    deadline = time.monotonic() + WAIT_SECONDS
    while (not condition()) and (time.monotonic() < deadline):
        QApplication.processEvents()
        time.sleep(0.01)
    assert condition()


def _FakeExe(folder: Path, name: str) -> str:
    exe = folder / f"{name}.exe"
    exe.write_bytes(b"MZ")
    return str(exe)


def _PickFile(monkeypatch, path: str) -> None:
    from automaton_manager.desktop.window import Rows

    monkeypatch.setattr(Rows.QFileDialog, "getOpenFileName", lambda *_args: (path, ""))


def _SavedExes(window) -> list[str]:
    return [Path(entry["exe"]).stem for entry in AgentConfig.Load(window.backend.dataDir).automatons]


def test_RowsAreAddedMovedAndDeletedInAgentJson(window, tmp_path: Path, monkeypatch) -> None:
    for name in ("ZZZ-Automaton", "GI-Automaton"):
        _PickFile(monkeypatch, _FakeExe(tmp_path, name))
        window.addButton.click()
    assert _SavedExes(window) == ["ZZZ-Automaton", "GI-Automaton"]
    assert [row.name for row in window.rows] == ["ZZZ-Automaton", "GI-Automaton"]
    window.rows[1].upButton.click()
    assert _SavedExes(window) == ["GI-Automaton", "ZZZ-Automaton"]
    # the top row cannot move further up
    window.rows[0].upButton.click()
    assert _SavedExes(window) == ["GI-Automaton", "ZZZ-Automaton"]
    window.rows[0].deleteButton.click()
    assert _SavedExes(window) == ["ZZZ-Automaton"]
    assert AgentConfig.Load(window.backend.dataDir).automatons[0]["dataDir"] == ""
    # every change reached the running agent (two adds, one move, one delete)
    assert window.backend.reloads == 4


def test_AddRefusesAFileThatIsNotAnExe(window, tmp_path: Path, monkeypatch) -> None:
    from automaton_manager.desktop.window import Rows

    notes = tmp_path / "notes.txt"
    notes.write_text("x", encoding="utf-8")
    _PickFile(monkeypatch, str(notes))
    refused = []
    monkeypatch.setattr(Rows.QMessageBox, "critical", lambda *args: refused.append(args[1]))
    window.addButton.click()
    assert refused == ["Can't add this automaton"]
    assert _SavedExes(window) == []


def test_RowsShowTheAgentsStatus(window, tmp_path: Path, monkeypatch) -> None:
    _PickFile(monkeypatch, _FakeExe(tmp_path, "ZZZ-Automaton"))
    window.addButton.click()
    window.backend.snapshot = [{"id": "ZZZ-Automaton", "status": {"state": "idle"}}]
    window.Refresh()
    assert window.rows[0].statusLabel.text().strip() == "idle"
    window.backend.snapshot = [{"id": "ZZZ-Automaton", "status": {"state": "broken", "problem": "the exe is missing"}}]
    window.Refresh()
    assert window.rows[0].statusLabel.text().strip() == "the exe is missing"


def _Pair(dataDir: Path) -> None:
    config = AgentConfig.Load(dataDir)
    config.managerUrl = FAKE_AGENT_URL
    config.agentToken = FAKE_TOKEN
    config.Save(dataDir)


def test_LocalServerAndRemoteServerExcludeEachOther(window) -> None:
    _Pair(window.backend.dataDir)
    window.serverAutostartAction.setChecked(False)
    window.remoteConnectAction.trigger()
    assert AgentConfig.Load(window.backend.dataDir).mode == SERVER
    assert window.backend.restarts == 1
    assert window.webTitle.text() == "Remote server"
    assert not window.webToggle.isVisibleTo(window)
    window.serverAutostartAction.trigger()
    assert window.remoteConnectAction.isChecked() is False
    assert AgentConfig.Load(window.backend.dataDir).mode == STANDALONE
    assert window.backend.IsRunning() is False
    assert DesktopConfig.Load(window.backend.dataDir).serverAutostart is True
    assert window.webTitle.text() == "Local server"


def test_StartingTheLocalServerDropsTheRemoteLink(window) -> None:
    _Pair(window.backend.dataDir)
    window.remoteConnectAction.trigger()
    window.webToggle.click()
    assert window.remoteConnectAction.isChecked() is False
    assert AgentConfig.Load(window.backend.dataDir).mode == STANDALONE
    assert window.backend.IsServing()
    assert window.webToggle.text() == "Stop server"
    window.webToggle.click()
    assert window.backend.IsRunning() is False
    assert window.webStatus.text() == "stopped"


def _PinShown(window) -> bool:
    from PySide6.QtWidgets import QLabel

    return any(label.text() == f"Pairing PIN: {FAKE_PIN}" for label in window.findChildren(QLabel))


def _FindOnLan(monkeypatch, result: str | None) -> None:
    from automaton_manager.shared import Discovery

    monkeypatch.setattr(Discovery, "Discover", lambda timeout=3.0: result)


def _ServerShown(window) -> str:
    from PySide6.QtWidgets import QLabel

    label = next(label for label in window.findChildren(QLabel) if label.text().startswith("Server: "))
    return label.text().split('"')[1]


def test_ConnectingFindsTheServerOnTheLanThenPairs(window, monkeypatch) -> None:
    _FindOnLan(monkeypatch, FAKE_LAN_SERVER)
    release = threading.Event()
    asked = {}

    def FakeRequest(serverUrl, clientId, name, onPin, cancel):
        asked.update(serverUrl=serverUrl, clientId=clientId)
        onPin(FAKE_PIN)
        release.wait(WAIT_SECONDS)
        return Pairing.PairResult(agentUrl=FAKE_AGENT_URL, agentToken=FAKE_TOKEN)

    monkeypatch.setattr(Pairing, "RequestPairing", FakeRequest)
    window.remoteConnectAction.trigger()
    _WaitFor(lambda: _PinShown(window))
    assert _ServerShown(window) == FAKE_LAN_SERVER
    release.set()
    _WaitFor(lambda: window.backend.restarts == 1)
    saved = AgentConfig.Load(window.backend.dataDir)
    assert (saved.mode, saved.managerUrl, saved.agentToken) == (SERVER, FAKE_AGENT_URL, FAKE_TOKEN)
    assert asked == {"serverUrl": FAKE_LAN_SERVER, "clientId": saved.clientId}
    assert window.remoteConnectAction.isChecked()
    assert window.serverAutostartAction.isChecked() is False


def test_CancellingThePairingTakesTheTickBack(window, monkeypatch) -> None:
    from PySide6.QtWidgets import QPushButton

    _FindOnLan(monkeypatch, FAKE_LAN_SERVER)

    def FakeRequest(serverUrl, clientId, name, onPin, cancel):
        # waits for Cancel, then ends without a result like the real one
        onPin(FAKE_PIN)
        cancel.wait(WAIT_SECONDS)

    monkeypatch.setattr(Pairing, "RequestPairing", FakeRequest)
    window.remoteConnectAction.trigger()
    _WaitFor(lambda: _PinShown(window))
    cancelButton = next(button for button in window.findChildren(QPushButton)
                        if (button.text() == "Cancel") and button.isVisible())
    cancelButton.click()
    _WaitFor(lambda: not window.remoteConnectAction.isChecked())
    assert AgentConfig.Load(window.backend.dataDir).mode == STANDALONE
    assert window.backend.restarts == 0


def test_AFailedPairingShowsWhy(window, monkeypatch) -> None:
    from automaton_manager.desktop.window import ManagerLink

    _FindOnLan(monkeypatch, FAKE_LAN_SERVER)
    shown = []
    monkeypatch.setattr(ManagerLink.QMessageBox, "warning", lambda *args: shown.append(args[2]))

    def FakeRequest(serverUrl, clientId, name, onPin, cancel):
        raise Pairing.PairingFailed("The request was rejected on the dashboard.")

    monkeypatch.setattr(Pairing, "RequestPairing", FakeRequest)
    window.remoteConnectAction.trigger()
    _WaitFor(lambda: bool(shown))
    assert shown == ["The request was rejected on the dashboard."]
    assert window.remoteConnectAction.isChecked() is False
    assert AgentConfig.Load(window.backend.dataDir).agentToken == ""


def test_NothingFoundOnTheLanTakesTheTickBack(window, monkeypatch) -> None:
    from automaton_manager.desktop.window import ManagerLink

    _FindOnLan(monkeypatch, None)
    shown = []
    monkeypatch.setattr(ManagerLink.QMessageBox, "information", lambda *args: shown.append(args[2]))
    window.remoteConnectAction.trigger()
    _WaitFor(lambda: bool(shown))
    assert shown[0].startswith("No manager found on this network.")
    assert window.remoteConnectAction.isChecked() is False
    assert AgentConfig.Load(window.backend.dataDir).mode == STANDALONE


def _MenuAction(window, text: str):
    from PySide6.QtGui import QAction

    return next(action for action in window.findChildren(QAction) if action.text() == text)


def test_PairWithAServerAsksForTheAddress(window, monkeypatch) -> None:
    from automaton_manager.desktop.window import ServerPairing

    monkeypatch.setattr(ServerPairing, "AskServerAddress", lambda _owner, _current: FAKE_SERVER)
    asked = []

    def FakeRequest(serverUrl, clientId, name, onPin, cancel):
        asked.append(serverUrl)
        return Pairing.PairResult(agentUrl=FAKE_AGENT_URL, agentToken=FAKE_TOKEN)

    monkeypatch.setattr(Pairing, "RequestPairing", FakeRequest)
    _MenuAction(window, "Pair with a server...").trigger()
    _WaitFor(lambda: window.backend.restarts == 1)
    assert asked == [FAKE_SERVER]


def test_NoAddressMeansNoPairing(window, monkeypatch) -> None:
    from automaton_manager.desktop.window import ServerPairing

    monkeypatch.setattr(ServerPairing, "AskServerAddress", lambda _owner, _current: "")
    _MenuAction(window, "Pair with a server...").trigger()
    assert window.backend.restarts == 0
    assert AgentConfig.Load(window.backend.dataDir).mode == STANDALONE


def test_FindServerPairsWithTheServerItFinds(window, monkeypatch) -> None:
    _Pair(window.backend.dataDir)
    window.serverAutostartAction.setChecked(False)
    window.remoteConnectAction.trigger()
    assert window.webFind.isVisibleTo(window)
    _FindOnLan(monkeypatch, FAKE_LAN_SERVER)
    asked = []

    def FakeRequest(serverUrl, clientId, name, onPin, cancel):
        asked.append(serverUrl)
        return Pairing.PairResult(agentUrl=FAKE_AGENT_URL, agentToken=FAKE_TOKEN)

    monkeypatch.setattr(Pairing, "RequestPairing", FakeRequest)
    window.webFind.click()
    _WaitFor(lambda: asked == [FAKE_LAN_SERVER])
    _WaitFor(lambda: window.webFind.text() == "Find server")


def test_AddingAnAutomatonOffersASavedAccount(window, tmp_path: Path, monkeypatch) -> None:
    from automaton_manager.agent.HoyolabAccounts import HoyolabAccounts
    from automaton_manager.desktop.window import AccountReuse, Rows

    def Seal(data: bytes) -> bytes:
        return bytes(255 - byte for byte in data)

    def Store(folder: Path) -> HoyolabAccounts:
        return HoyolabAccounts(folder, protect=Seal, unprotect=Seal)

    monkeypatch.setattr(Rows, "HoyolabAccounts", Store)
    account = {"ltoken_v2": "invented-token", "ltuid_v2": "100000009", "uids": {"genshin": "700000001",
                                                                                 "zzz": "1500000003"}}
    Store(window.backend.dataDir).SetEnabled("100000009", "genshin", uid="700000001", baseAccount=account)
    asked = []

    def Answer(_owner, _title, text):
        asked.append(text)
        return AccountReuse.QMessageBox.StandardButton.Yes

    monkeypatch.setattr(AccountReuse.QMessageBox, "question", Answer)
    _PickFile(monkeypatch, _FakeExe(tmp_path, "ZZZ-Automaton"))
    window.addButton.click()
    assert asked == ["A saved HoYoLAB account (uid 1500000003) also has Zenless Zone Zero.\nUse it for ZZZ-Automaton?"]
    assert Store(window.backend.dataDir).Load()[0]["enabled"] == ["genshin", "zzz"]


def test_ThemeToggleIsSavedInDesktopJson(window) -> None:
    window.themeButton.click()
    assert DesktopConfig.Load(window.backend.dataDir).uiTheme == "light"
    window.themeButton.click()
    assert DesktopConfig.Load(window.backend.dataDir).uiTheme == "dark"


def _WriteManifest(folder: Path, app: str) -> None:
    manifest = {**ManifestJson(), "app": app}
    (folder / f"{app}.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def _AddAutomatons(window, tmp_path: Path, monkeypatch, names: tuple[str, ...]) -> None:
    for name in names:
        folder = tmp_path / name
        folder.mkdir()
        _WriteManifest(folder, name)
        _PickFile(monkeypatch, _FakeExe(folder, name))
        window.addButton.click()


def _Messages(monkeypatch, module, kind: str) -> list[tuple[str, str]]:
    shown: list[tuple[str, str]] = []
    monkeypatch.setattr(module.QMessageBox, kind, lambda *args: shown.append(args[1:3]))
    return shown


def test_RunOptionsAreAutoSavedIntoAgentJson(window, tmp_path: Path, monkeypatch) -> None:
    _AddAutomatons(window, tmp_path, monkeypatch, ("ZZZ-Automaton",))
    row = window.rows[0]
    row.enabled.setChecked(False)
    row.launchMode.Set("Do dailies")
    row.onFinish.Set("Close the game")
    row.timeout.setText("900")
    window.gTimeout.setText("1200")
    window.gStall.setText("0")
    window.gWhenDone.Set("Shutdown PC")
    window._AutosaveTick()
    saved = AgentConfig.Load(window.backend.dataDir)
    assert saved.automatons[0] | {"exe": "", "dataDir": ""} == {"exe": "", "dataDir": "", "enabled": False,
                                                              "launchMode": "dailies", "onFinish": "close",
                                                              "timeout": 900}
    assert (saved.launchTimeout, saved.stallTimeout, saved.whenDone) == (1200, 0, "shutdown")
    assert window.autosaveLabel.text() == "Saved"


def test_TheWindowOpensWithTheSavedRunOptions(tmp_path: Path, monkeypatch) -> None:
    widgets = pytest.importorskip("PySide6.QtWidgets")
    from automaton_manager.desktop import Autostart
    from automaton_manager.desktop.MainWindow import MainWindow

    folder = tmp_path / "GI-Automaton"
    folder.mkdir()
    _WriteManifest(folder, "GI-Automaton")
    config = AgentConfig.Load(tmp_path)
    config.automatons = [{"exe": _FakeExe(folder, "GI-Automaton"), "dataDir": "", "enabled": False,
                          "launchMode": "dailies", "onFinish": "sleep", "timeout": 300}]
    config.stallTimeout = 120
    config.whenDone = "hibernate"
    config.Save(tmp_path)
    monkeypatch.setattr(Autostart, "IsEnabled", lambda: False)
    app = widgets.QApplication.instance() or widgets.QApplication([])
    shown = MainWindow(FakeBackend(tmp_path), LogBuffer())
    row = shown.rows[0]
    assert (row.enabled.isChecked(), row.launchMode.Get(), row.onFinish.Get(), row.timeout.text()) == (
        False, "Do dailies", "Suspend PC", "300")
    assert shown.gStall.text() == "120"
    # this PC cannot hibernate: the option is not offered and the saved one falls back to doing nothing
    assert [shown.gWhenDone.itemText(index) for index in range(shown.gWhenDone.count())] == [
        "Do nothing", "Suspend PC", "Shutdown PC"]
    assert shown.gWhenDone.Get() == "Do nothing"
    shown.deleteLater()
    app.processEvents()


def test_RunAllRunsTheEnabledRowsTopToBottom(window, tmp_path: Path, monkeypatch) -> None:
    _AddAutomatons(window, tmp_path, monkeypatch, ("ZZZ-Automaton", "GI-Automaton", "HSR-Automaton"))
    window.rows[0].launchMode.Set("Do dailies")
    window.rows[0].onFinish.Set("Minimize the game")
    window.rows[1].enabled.setChecked(False)
    window.rows[2].timeout.setText("600")
    window.runButton.click()
    steps = window.backend.engine.started[0]
    assert [(step.automaton, step.target, step.onFinish, step.timeout) for step in steps] == [
        ("ZZZ-Automaton", "dailies", "minimize", 0), ("HSR-Automaton", "", "none", 600)]
    assert AgentConfig.Load(window.backend.dataDir).automatons[1]["enabled"] is False
    assert (window.runButton.isEnabled(), window.stopButton.isEnabled()) == (False, True)
    window.stopButton.click()
    assert window.backend.engine.stopEvent.is_set()
    assert window.stopButton.isEnabled() is False
    window.backend.engine.Finish()
    window.Refresh()
    assert (window.runButton.isEnabled(), window.stopButton.isEnabled()) == (True, False)


def test_RunAllSaysWhatToFixFirst(window, monkeypatch) -> None:
    from automaton_manager.desktop.window import RunControl

    shown = _Messages(monkeypatch, RunControl, "critical")
    window.backend.engine.problems = ["No automatons are enabled."]
    window.runButton.click()
    assert shown == [("Can't start the run", "Fix these first:\n\n- No automatons are enabled.")]
    assert window.runButton.isEnabled()


def test_AHaltedLocalRunSaysWhyButARemoteOneDoesNot(window, monkeypatch) -> None:
    from automaton_manager.desktop.window import RunControl

    shown = _Messages(monkeypatch, RunControl, "critical")
    window.runButton.click()
    window.backend.engine.Finish("ZZZ-Automaton: timed out after 1800s waiting for EndScreen")
    window.Refresh()
    window.Refresh()
    assert shown == [("Run stopped", "ZZZ-Automaton: timed out after 1800s waiting for EndScreen")]
    # a run the dashboard started still greys the buttons out, and ends without a modal
    window.backend.engine.running = True
    window.Refresh()
    assert window.runButton.isEnabled() is False
    window.backend.engine.Finish("GI-Automaton: exited")
    window.Refresh()
    assert len(shown) == 1


def test_AGameOpenWithoutItsAutomatonOffersToStartIt(window, tmp_path: Path, monkeypatch) -> None:
    from automaton_manager.desktop.window import Rows

    warned = _Messages(monkeypatch, Rows, "warning")
    _AddAutomatons(window, tmp_path, monkeypatch, ("ZZZ-Automaton",))
    row = window.rows[0]
    window.backend.snapshot = [{"id": "ZZZ-Automaton", "status": {"state": "closed"}, "missing": True}]
    window.Refresh()
    assert row.missingLabel.isVisibleTo(window) and row.startButton.isVisibleTo(window)
    window.backend.startProblem = "ZZZ-Automaton's game isn't open"
    row.startButton.click()
    assert warned == [("Start automaton", "ZZZ-Automaton's game isn't open")]
    window.backend.startProblem = ""
    row.startButton.click()
    assert window.backend.startedAutomatons == ["ZZZ-Automaton", "ZZZ-Automaton"]
    assert not row.startButton.isVisibleTo(window)


class FakeDailyTask:
    """The Windows scheduled task behind the Schedule menu, kept in memory."""

    def __init__(self, monkeypatch, at: str = "") -> None:
        from automaton_manager.desktop import DailyRun

        self.at = at
        monkeypatch.setattr(DailyRun, "ScheduledTime", lambda: self.at)
        monkeypatch.setattr(DailyRun, "SetSchedule", self._Set)
        monkeypatch.setattr(DailyRun, "ClearSchedule", self._Clear)

    def _Set(self, value: str) -> str:
        self.at = value
        return ""

    def _Clear(self) -> str:
        self.at = ""
        return ""


def _ScheduleMenu(window):
    from PySide6.QtWidgets import QMenu

    menu = QMenu(window)
    window._RebuildScheduleMenu(menu)
    return menu


def _TypeTime(monkeypatch, value: str) -> None:
    from automaton_manager.desktop.window import Schedule

    monkeypatch.setattr(Schedule.QInputDialog, "exec", lambda _dialog: bool(value))
    monkeypatch.setattr(Schedule.QInputDialog, "textValue", lambda _dialog: value)


def test_TheScheduleMenuTurnsTheDailyQueueRunOnAndOff(window, monkeypatch) -> None:
    task = FakeDailyTask(monkeypatch)
    menu = _ScheduleMenu(window)
    assert [(action.text(), action.isEnabled()) for action in menu.actions() if not action.isSeparator()] == [
        ("Run the queue daily", True), ("Change time...", False), ("Not scheduled", False)]
    _TypeTime(monkeypatch, "23:59")
    menu.actions()[0].trigger()
    assert (task.at, window.scheduleVar.Get()) == ("23:59", True)
    menu = _ScheduleMenu(window)
    assert [action.text() for action in menu.actions()][-1].startswith("Next run: ")
    assert menu.actions()[1].isEnabled()
    menu.actions()[0].trigger()
    assert (task.at, window.scheduleVar.Get()) == ("", False)


def test_CancellingTheTimeLeavesTheDailyRunOff(window, monkeypatch) -> None:
    task = FakeDailyTask(monkeypatch)
    menu = _ScheduleMenu(window)
    _TypeTime(monkeypatch, "")
    menu.actions()[0].trigger()
    assert (task.at, window.scheduleVar.Get()) == ("", False)


def test_TheDailyRunIsHandedToTheOpenWindowWithoutModals(window, tmp_path: Path, monkeypatch) -> None:
    from PySide6.QtWidgets import QApplication

    from automaton_manager.desktop import SingleInstance
    from automaton_manager.desktop.window import RunControl

    shown = _Messages(monkeypatch, RunControl, "critical")
    _AddAutomatons(window, tmp_path, monkeypatch, ("ZZZ-Automaton",))
    window.backend.engine.problems = ["No automatons are enabled."]
    assert window._InstanceRunQueue() == SingleInstance.REPLY_OK
    QApplication.processEvents()
    assert window.backend.engine.started == []
    window.backend.engine.problems = []
    assert window._InstanceRunQueue() == SingleInstance.REPLY_OK
    _WaitFor(lambda: window.backend.engine.started)
    assert window._InstanceRunQueue() == SingleInstance.REPLY_BUSY
    window.backend.engine.Finish("ZZZ-Automaton: exited")
    window.Refresh()
    assert shown == []

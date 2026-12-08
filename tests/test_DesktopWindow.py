"""The desktop window (Qt offscreen) against a fake backend: Add Automaton (the game, the exe search with its
dialogs, the file picker when nothing is found or for Add manually) and the rows saved to agent.json, the game
opened without its automaton, the local/remote server toggles and pairing with a server by PIN (RequestPairing
faked)."""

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
from automaton_manager.updates.ExeUpdater import ExeUpdater
from automaton_manager.updates.Published import Release

WAIT_SECONDS = 5
FAKE_PIN = "4821"
# invented values: never a real server or token
FAKE_SERVER = "manager.example"
FAKE_LAN_SERVER = "http://lan-manager.example:8421"
FAKE_AGENT_URL = "wss://manager.example/ws/agent"
FAKE_TOKEN = "invented-agent-token"


class FakeBackend:
    def __init__(self, dataDir: Path) -> None:
        self.dataDir = dataDir
        self.problem = ""
        self.mode = ""
        self.running = False
        self.restarts = 0
        self.reloads = 0
        self.snapshot: list[dict] = []
        self.startedAutomatons: list[str] = []
        self.startProblem = ""
        # not the exe: no update unless a test gives it a release
        self.updater = ExeUpdater(None)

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

    def StartAutomaton(self, name: str) -> str:
        self.startedAutomatons.append(name)
        return self.startProblem


def test_ANewerReleaseShowsTheUpdateBanner(window, tmp_path: Path) -> None:
    window.backend.updater = ExeUpdater(tmp_path / "AutomatonManager.exe",
                                        latestRelease=lambda: Release("99.0.0", "page", "exe", 1, ""))
    window.Refresh()
    assert window.updateBanner.isHidden()
    window.backend.updater.Check()
    window.Refresh()
    assert not window.updateBanner.isHidden()
    assert "99.0.0 is available" in window.updateLabel.text()
    assert window.updateButton.isEnabled()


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
    # the file handler sits on the root logger, shared by every test
    shown.debugLogFile.Disable()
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


class FakeSearch:
    """Add Automaton's game pick, exe search and dialogs, with the answers given to them; never the real disk."""

    def __init__(self, monkeypatch, game: str = "Zenless Zone Zero") -> None:
        from automaton_manager.desktop.window import AddAutomaton

        self.game = game
        self.running: list[str] = []
        self.drives: list[Path] = []
        self.indexed: list[Path] = []
        self.picked = ""
        self.browsed = ""
        self.browse = True
        self.offered: list[list[str]] = []
        self.notFound: list[str] = []
        self.pickers = 0
        monkeypatch.setattr(AddAutomaton, "PickGame", self._PickGame)
        monkeypatch.setattr(AddAutomaton, "RunningExePaths", lambda _exeName: list(self.running))
        monkeypatch.setattr(AddAutomaton, "SearchDrives", lambda: list(self.drives))
        monkeypatch.setattr(AddAutomaton, "IndexSearch", lambda _root, _exeName, _cancelled: list(self.indexed))
        monkeypatch.setattr(AddAutomaton, "ChooseFound", self._ChooseFound)
        monkeypatch.setattr(AddAutomaton, "AskBrowse", self._AskBrowse)
        monkeypatch.setattr(AddAutomaton.QFileDialog, "getOpenFileName", self._Browsed)

    def _PickGame(self, _owner, _iconColor: str) -> str:
        return self.game

    def _ChooseFound(self, _owner, _exeName: str, paths: list[Path]) -> str:
        self.offered.append([str(path) for path in paths])
        return self.picked or (str(paths[0]) if (len(paths) == 1) else "")

    def _AskBrowse(self, _owner, exeName: str) -> bool:
        self.notFound.append(exeName)
        return self.browse

    def _Browsed(self, *_args):
        self.pickers += 1
        return (self.browsed, "")


def _Add(window, search: FakeSearch, path: str) -> None:
    """Add Automaton with `path` the one exe found, and Add."""
    search.running = [path]
    window.addButton.click()
    _WaitFor(lambda: window.addButton.isEnabled())


def _SavedExes(window) -> list[str]:
    return [Path(entry["exe"]).stem for entry in AgentConfig.Load(window.backend.dataDir).automatons]


def test_RowsAreAddedAndDeletedInAgentJson(window, tmp_path: Path, monkeypatch) -> None:
    search = FakeSearch(monkeypatch)
    for name in ("ZZZ-Automaton", "GI-Automaton"):
        _Add(window, search, _FakeExe(tmp_path, name))
    assert search.offered == [[str(tmp_path / "ZZZ-Automaton.exe")], [str(tmp_path / "GI-Automaton.exe")]]
    assert _SavedExes(window) == ["ZZZ-Automaton", "GI-Automaton"]
    assert [row.name for row in window.rows] == ["ZZZ-Automaton", "GI-Automaton"]
    window.rows[0].deleteButton.click()
    assert _SavedExes(window) == ["GI-Automaton"]
    assert AgentConfig.Load(window.backend.dataDir).automatons[0] == {"exe": str(tmp_path / "GI-Automaton.exe"),
                                                                      "dataDir": ""}
    # every change reached the running agent (two adds, one delete)
    assert window.backend.reloads == 3


def test_SeveralFoundAreListedAndListedOnesAreNotOfferedAgain(window, tmp_path: Path, monkeypatch) -> None:
    search = FakeSearch(monkeypatch)
    first = _FakeExe(tmp_path, "ZZZ-Automaton")
    _Add(window, search, first)
    second = tmp_path / "copy" / "ZZZ-Automaton.exe"
    second.parent.mkdir()
    second.write_bytes(b"MZ")
    third = tmp_path / "other" / "ZZZ-Automaton.exe"
    third.parent.mkdir()
    third.write_bytes(b"MZ")
    search.running = [first, str(second)]
    search.drives = [tmp_path]
    search.indexed = [Path(first), third]
    search.picked = str(third)
    window.addButton.click()
    _WaitFor(lambda: len(window.rows) == 2)
    assert search.offered[1:] == [[str(second), str(third)]]
    assert Path(window.rows[1].entry["exe"]) == third


def test_NothingFoundOffersTheFilePicker(window, tmp_path: Path, monkeypatch) -> None:
    search = FakeSearch(monkeypatch)
    search.drives = [tmp_path / "empty"]
    search.browsed = _FakeExe(tmp_path, "ZZZ-Automaton")
    window.addButton.click()
    _WaitFor(lambda: len(window.rows) == 1)
    assert (search.notFound, search.pickers) == (["ZZZ-Automaton.exe"], 1)
    search.browse = False
    window.addButton.click()
    _WaitFor(lambda: len(search.notFound) == 2)
    _WaitFor(lambda: window.addButton.isEnabled())
    assert (len(window.rows), search.pickers) == (1, 1)


def test_AddManuallyGoesStraightToTheFilePicker(window, tmp_path: Path, monkeypatch) -> None:
    from automaton_manager.desktop.window.GamePicker import MANUAL

    search = FakeSearch(monkeypatch, game=MANUAL)
    search.running = [_FakeExe(tmp_path, "GI-Automaton")]
    search.browsed = _FakeExe(tmp_path, "ZZZ-Automaton")
    window.addButton.click()
    assert (search.offered, search.notFound, search.pickers) == ([], [], 1)
    assert _SavedExes(window) == ["ZZZ-Automaton"]
    assert window.addButton.isEnabled()


def test_CancellingTheGamePickAddsNothing(window, monkeypatch) -> None:
    search = FakeSearch(monkeypatch, game="")
    window.addButton.click()
    assert window.addButton.isEnabled()
    assert (search.offered, search.notFound, search.pickers, _SavedExes(window)) == ([], [], 0, [])


def test_AddRefusesAFileThatIsNotAnExe(window, tmp_path: Path, monkeypatch) -> None:
    from automaton_manager.desktop.window import Rows

    notes = tmp_path / "notes.txt"
    notes.write_text("x", encoding="utf-8")
    search = FakeSearch(monkeypatch)
    refused = []
    monkeypatch.setattr(Rows.QMessageBox, "critical", lambda *args: refused.append(args[1]))
    _Add(window, search, str(notes))
    assert refused == ["Can't add this automaton"]
    assert _SavedExes(window) == []


def test_RowsShowTheAgentsStatus(window, tmp_path: Path, monkeypatch) -> None:
    _Add(window, FakeSearch(monkeypatch), _FakeExe(tmp_path, "ZZZ-Automaton"))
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

    search = FakeSearch(monkeypatch)
    monkeypatch.setattr(AccountReuse.QMessageBox, "question", Answer)
    _Add(window, search, _FakeExe(tmp_path, "ZZZ-Automaton"))
    assert asked == ["A saved HoYoLAB account (uid 1500000003) also has Zenless Zone Zero.\nUse it for ZZZ-Automaton?"]
    assert Store(window.backend.dataDir).Load()[0]["enabled"] == ["genshin", "zzz"]


def test_ThemeToggleIsSavedInDesktopJson(window) -> None:
    window.themeButton.click()
    assert DesktopConfig.Load(window.backend.dataDir).uiTheme == "light"
    window.themeButton.click()
    assert DesktopConfig.Load(window.backend.dataDir).uiTheme == "dark"


def test_TheDebugLogFileIsOffUntilTickedAndThenTakesDebugLines(window) -> None:
    import logging

    debugLog = window.backend.dataDir / "logs" / "automaton_manager.log"
    action = _MenuAction(window, "Write a debug log file")
    assert not action.isChecked()
    logging.getLogger("automaton_manager.agent").debug("before the tick")
    assert not debugLog.exists()

    action.trigger()
    assert DesktopConfig.Load(window.backend.dataDir).debugLogFile
    logging.getLogger("automaton_manager.agent").debug("a debug line")
    action.trigger()
    logging.getLogger("automaton_manager.agent").debug("after the untick")

    written = debugLog.read_text(encoding="utf-8")
    assert "a debug line" in written
    assert "after the untick" not in written
    assert not DesktopConfig.Load(window.backend.dataDir).debugLogFile


def test_TheDebugLogFileTickIsRestoredAtLaunch(tmp_path: Path, monkeypatch) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    from automaton_manager.desktop import Autostart
    from automaton_manager.desktop.MainWindow import MainWindow

    monkeypatch.setattr(Autostart, "IsEnabled", lambda: False)
    DesktopConfig(debugLogFile=True).Save(tmp_path)
    app = widgets.QApplication.instance() or widgets.QApplication([])
    shown = MainWindow(FakeBackend(tmp_path), LogBuffer())
    try:
        assert _MenuAction(shown, "Write a debug log file").isChecked()
        assert shown.debugLogFile.IsEnabled()
    finally:
        shown.debugLogFile.Disable()
        shown.deleteLater()
        app.processEvents()


def _WriteManifest(folder: Path, app: str) -> None:
    manifest = {**ManifestJson(), "app": app}
    (folder / f"{app}.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def _AddAutomatons(window, tmp_path: Path, monkeypatch, names: tuple[str, ...]) -> None:
    for name in names:
        folder = tmp_path / name
        folder.mkdir()
        _WriteManifest(folder, name)
        _Add(window, FakeSearch(monkeypatch), _FakeExe(folder, name))


def _Messages(monkeypatch, module, kind: str) -> list[tuple[str, str]]:
    shown: list[tuple[str, str]] = []
    monkeypatch.setattr(module.QMessageBox, kind, lambda *args: shown.append(args[1:3]))
    return shown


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

"""The desktop client's window (Ultra's gui/app.py): assembles every mixin onto one QMainWindow subclass. Each mixin is
logic only (the built UI lives in window/Layout.py); this file owns __init__ (the startup sequence) and Start, which
brings up the tray, the single-instance listener, the timers and the backend. Closing the window hides it to the
tray; Quit in the tray is the way out."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMainWindow

from automaton_manager import VERSION
from automaton_manager.desktop import Elevation, SingleInstance
from automaton_manager.desktop.Backend import Backend
from automaton_manager.desktop.hoyolab.MainThreadCall import MainThreadCall
from automaton_manager.desktop.LogBuffer import LogBuffer
from automaton_manager.desktop.window.Instance import InstanceMixin
from automaton_manager.desktop.window.Layout import LayoutMixin
from automaton_manager.desktop.window.Log import LogMixin
from automaton_manager.desktop.window.ManagerLink import ManagerLinkMixin
from automaton_manager.desktop.window.Rows import RowsMixin
from automaton_manager.desktop.window.RunControl import AUTOSAVE_MS, RunControlMixin
from automaton_manager.desktop.window.Schedule import ScheduleMixin
from automaton_manager.desktop.window.Server import ServerMixin
from automaton_manager.desktop.window.Tray import TrayMixin
from automaton_manager.desktop.window.UiState import UiStateMixin

WINDOW_SIZE = (1400, 760)
MIN_WINDOW_SIZE = (1000, 400)
LOG_DRAIN_MS = 100
# the agent's view of the automatons and the link state
REFRESH_MS = 1000
SERVER_AUTOSTART_DELAY_MS = 300


class WindowEvents(QMainWindow):
    """Qt's event overrides, routed to the mixins' handlers."""

    def closeEvent(self, event: QCloseEvent) -> None:
        # the X button minimizes to tray (Tray's _OnClose); actual exit only happens via _Quit(), which calls close()
        # for real after teardown
        if self.quitting:
            event.accept()
            return
        event.ignore()
        self._OnClose()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        self._OnMinimize(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._OnConfigure(event)

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        self._OnConfigure(event)


class MainWindow(LayoutMixin, ScheduleMixin, InstanceMixin, ManagerLinkMixin, UiStateMixin, RowsMixin,
                 RunControlMixin, ServerMixin, LogMixin, TrayMixin, WindowEvents):
    def __init__(self, backend: Backend, logBuffer: LogBuffer) -> None:
        super().__init__()
        self.backend = backend
        self.logBuffer = logBuffer
        self.mainThread = MainThreadCall(self)
        # False once _Quit() starts tearing down
        self.alive = True
        self.quitting = False
        # constructed before ANY geometry call below: resizeEvent/moveEvent can fire as a side effect of
        # resize()/setMinimumSize()/move() themselves, and _OnConfigure needs this timer to already exist
        self._geomSaveTimer = QTimer(self)
        self._geomSaveTimer.setSingleShot(True)
        self._geomSaveTimer.timeout.connect(self._SaveUiState)

        elevated = Elevation.IsAdmin()
        self.setWindowTitle(f"Automaton Manager v{VERSION} " + ("(Administrator)" if elevated else "(NOT ELEVATED)"))
        self.setWindowIcon(self.AppIcon())
        self.resize(*WINDOW_SIZE)
        self.setMinimumSize(*MIN_WINDOW_SIZE)

        self._InitState()
        self._BuildMenubar()
        self._BuildToolbar()
        # hosts the list panel + side panel
        self._BuildCentralWidget()

        initial = self._LoadInitial()
        # before _Populate/show: no flash of the wrong theme
        self._ApplyTheme(initial.uiTheme)
        if initial.windowGeometry:
            self._RestoreGeometry(initial.windowGeometry)
        self._Populate(initial)

    def _InitState(self) -> None:
        self.rows: list = []
        # replaced by _ApplyTheme(initial.uiTheme)
        self.theme = "dark"
        self.tray = None
        self.instanceListener = None
        self._pairing = None
        self._managerConnected = False
        self._shownServing = False
        self._shownLogCount = 0
        self._savedRunOptions: dict = {}
        # a RUN ALL from this window: its halt pops a modal, a run the dashboard started does not
        self._localRun = False
        # the run came from the daily schedule: its halt is logged, never a modal
        self._runUnattended = False

    def Start(self, minimized: bool) -> None:
        self._StartTimers()
        self._StartBackground()
        if minimized:
            self.hide()
        else:
            self.show()
        if self.remoteConnectVar.Get():
            self.backend.Start()
        elif self.serverAutostartVar.Get():
            QTimer.singleShot(SERVER_AUTOSTART_DELAY_MS, self._StartServer)

    def _StartTimers(self) -> None:
        self._logTimer = QTimer(self)
        self._logTimer.timeout.connect(self._DrainLog)
        self._logTimer.start(LOG_DRAIN_MS)
        self._refreshTimer = QTimer(self)
        self._refreshTimer.timeout.connect(self.Refresh)
        self._refreshTimer.start(REFRESH_MS)
        self._autosaveTimer = QTimer(self)
        self._autosaveTimer.timeout.connect(self._AutosaveTick)
        self._autosaveTimer.start(AUTOSAVE_MS)

    def _StartBackground(self) -> None:
        self._InitTray()
        # Single-instance control channel: a second launch signals this listener, which brings the window back
        # instead of opening a new one.
        self.instanceListener = SingleInstance.InstanceListener({SingleInstance.VERB_SHOW: self._InstanceShow,
                                                                 SingleInstance.VERB_RUNQUEUE: self._InstanceRunQueue})
        self.instanceListener.Start()

    def Refresh(self) -> None:
        self._RefreshRowStatus()
        self._WatchRun()
        self._WatchServer()
        self._WatchManagerLink()

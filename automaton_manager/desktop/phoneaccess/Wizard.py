"""The phone access wizard (Settings > Phone access wizard): one flat dialog with a page at a time and a footer whose
buttons each page picks. Background work goes to worker threads and comes back through MainThreadCall, like the
pairing dialog; the decisions between pages are in WizardFlow."""

from __future__ import annotations

import threading
from collections.abc import Callable

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from automaton_manager.desktop.framework.Theme import TokensFor
from automaton_manager.desktop.hoyolab.AccountPicker import CenterOver
from automaton_manager.desktop.hoyolab.MainThreadCall import MainThreadCall, Quietly
from automaton_manager.desktop.phoneaccess import Strings
from automaton_manager.desktop.phoneaccess.pages.AddressPage import AddressPage
from automaton_manager.desktop.phoneaccess.pages.DdnsPages import (
    CredentialsPage,
    PortClosedPage,
    RouterPage,
    ServicePage,
)
from automaton_manager.desktop.phoneaccess.pages.Pages import Page
from automaton_manager.desktop.phoneaccess.pages.PhonePage import PhonePage
from automaton_manager.desktop.phoneaccess.pages.SetupPage import SetupPage
from automaton_manager.desktop.phoneaccess.pages.StartPages import FindPage, HasAddressPage, IntroPage, WherePage
from automaton_manager.desktop.phoneaccess.pages.SummaryPage import SummaryPage
from automaton_manager.desktop.phoneaccess.WizardFlow import FlowState, WizardFlow

# the height follows the page shown
DIALOG_WIDTH = 520
FIT_SETTLE_MS = 30
PAGE_CLASSES = {
    "intro": IntroPage, "where": WherePage, "find": FindPage, "hasAddress": HasAddressPage, "address": AddressPage, "service": ServicePage, "credentials": CredentialsPage,
    "setup": SetupPage, "portClosed": PortClosedPage, "router": RouterPage, "phone": PhonePage,
    "summary": SummaryPage,
}

type Done = Callable[[object, Exception | None], None]


class PhoneAccessWizard(WizardFlow, QDialog):
    def __init__(self, window, state: dict) -> None:
        """`state`: the window panel's last view of phone access (PhonePanel.PanelState)."""
        super().__init__(window)
        self.mainWindow = window
        self.backend = window.backend
        self.state = state
        self.tokens = TokensFor(window.theme)
        self.mainThread = MainThreadCall(self)
        self.flow = FlowState()
        self.busy = 0
        self.closed = False
        self.history: list[str] = []
        self.current = ""
        self._fitPending = False
        self.setWindowTitle(Strings.TITLE)
        self.setModal(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        footer = self._BuildFooter()
        # one page shown at a time; hidden ones take no room, so the layout's height is the current page's
        self.pages: dict[str, Page] = {}
        for name, pageClass in PAGE_CLASSES.items():
            self.pages[name] = pageClass(self)
            self.pages[name].hide()
            layout.addWidget(self.pages[name])
        layout.addWidget(footer)
        self.finished.connect(self._Closed)

    def _Button(self, text: str, objectName: str, clicked: Callable[[], None]) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName(objectName)
        # Enter in a field goes through OnNext; a default button would take it a second time
        button.setAutoDefault(False)
        button.clicked.connect(lambda _checked=False: clicked())
        return button

    def _BuildFooter(self) -> QWidget:
        footer = QWidget()
        row = QHBoxLayout(footer)
        row.setContentsMargins(20, 12, 20, 16)
        row.setSpacing(8)
        self.cancelButton = self._Button(Strings.CANCEL, "", self.reject)
        self.leftButton = self._Button("", "", lambda: self.Page().LeftButton())
        self.backButton = self._Button(Strings.BACK, "", self.Back)
        self.retryButton = self._Button("", "", lambda: self.Page().Retry())
        self.nextButton = self._Button(Strings.NEXT, "primary", self.OnNext)
        row.addWidget(self.cancelButton)
        row.addWidget(self.leftButton)
        row.addStretch(1)
        for button in (self.backButton, self.retryButton, self.nextButton):
            row.addWidget(button)
        return footer

    def Start(self) -> None:
        self.GoTo("summary" if self.state.get("url") else "intro")
        self._FitToPage()

    def Page(self) -> Page:
        return self.pages[self.current]

    def GoTo(self, name: str) -> None:
        if self.current and (self.current != name):
            leaving = self.Page()
            leaving.Left()
            if not leaving.transient:
                self.history.append(self.current)
        self._Show(name, forward=True)

    def Back(self) -> None:
        if not self.history:
            return
        self.Page().Left()
        self._Show(self.history.pop(), forward=False)

    def _Show(self, name: str, forward: bool) -> None:
        if self.current:
            self.Page().hide()
        self.current = name
        page = self.pages[name]
        page.show()
        page.Entered(forward)
        self.SyncFooter()

    def SyncFooter(self) -> None:
        if not self.current:
            return
        page = self.Page()
        idle = self.busy == 0
        self.backButton.setVisible(page.showBack and bool(self.history))
        self.backButton.setEnabled(idle)
        self.leftButton.setText(page.leftText)
        self.leftButton.setVisible(page.leftText != "")
        self.leftButton.setEnabled(idle)
        self.cancelButton.setVisible(page.showCancel)
        self.retryButton.setText(page.retryText)
        self.retryButton.setVisible(page.RetryShown())
        self.retryButton.setEnabled(idle)
        self.nextButton.setText(page.nextText)
        self.nextButton.setVisible(page.nextText != "")
        self.nextButton.setEnabled(idle and page.CanNext())
        if not self._fitPending:
            # after the page's own changes of this round (an error line, a note under a row) are laid out
            self._fitPending = True
            QTimer.singleShot(0, self._FitToPage)

    def _FitToPage(self) -> None:
        """The dialog takes the current page's height and is centered over the window again when that changes."""
        self._fitPending = False
        if self.closed:
            return
        layout = self.layout()
        layout.activate()
        if layout.hasHeightForWidth():
            height = layout.totalHeightForWidth(DIALOG_WIDTH)
        else:
            height = layout.totalSizeHint().height()
        if self.isVisible() and (self.size().toTuple() == (DIALOG_WIDTH, height)):
            return
        self.setFixedSize(DIALOG_WIDTH, height)
        CenterOver(self.mainWindow, self, (DIALOG_WIDTH, height))
        # wrapped labels can measure once more after the new size is laid out; this stops once the height holds
        QTimer.singleShot(FIT_SETTLE_MS, self._FitToPage)

    def OnNext(self) -> None:
        if self.nextButton.isVisible() and self.nextButton.isEnabled():
            self.Page().Next()
            self.SyncFooter()

    def Run(self, work: Callable[[], object], done: Done, busy: bool = True) -> None:
        """`work` on a worker thread, then `done(result, error)` on the main thread unless the wizard closed first.
        While a busy call is out the footer's buttons wait."""
        if busy:
            self.busy += 1
            self.SyncFooter()

        def Work() -> None:
            try:
                result, error = work(), None
            except Exception as caught:
                result, error = None, caught
            # the wizard may be gone by now, and its MainThreadCall with it
            Quietly(lambda: self.mainThread.Soon(lambda: self._Deliver(done, result, error, busy)))

        threading.Thread(target=Work, name="phone-access", daemon=True).start()

    def _Deliver(self, done: Done, result, error: Exception | None, busy: bool) -> None:
        if busy:
            self.busy -= 1
        if self.closed:
            return
        done(result, error)
        self.SyncFooter()

    def _Closed(self, _result: int) -> None:
        self.closed = True
        if self.current:
            self.Page().Left()
        self.mainWindow._PhoneWizardClosed()
        self.deleteLater()

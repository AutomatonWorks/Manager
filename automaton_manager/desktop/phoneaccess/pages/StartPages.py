"""The wizard's first pages: the intro, where the manager runs, finding and pairing another device on the LAN, and
whether it already has an https address."""

from __future__ import annotations

from automaton_manager.agent.AgentConfig import SERVER, AgentConfig
from automaton_manager.desktop.Backend import WebUrl
from automaton_manager.desktop.phoneaccess import Strings
from automaton_manager.desktop.phoneaccess.NetworkChecks import Host
from automaton_manager.desktop.phoneaccess.pages.Pages import Page, TilePicker
from automaton_manager.desktop.window.connection import ManagerLink

THIS_PC = "thisPc"
OTHER_DEVICE = "otherDevice"


class IntroPage(Page):
    showBack = False

    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.Heading(Strings.INTRO_HEADING)
        self.Text(Strings.INTRO_TEXT)

    def Next(self) -> None:
        self.wizard.GoTo("where")


class WherePage(Page):
    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.remoteNow = False
        self.serverHost = ""
        self.Heading(Strings.WHERE_HEADING)
        self.tiles = TilePicker([(THIS_PC, Strings.WHERE_THIS_PC, ""),
                                 (OTHER_DEVICE, Strings.WHERE_OTHER, Strings.WHERE_OTHER_SUB)], self._Picked,
                                self._Clicked)
        self.body.addWidget(self.tiles)
        self.leavesServer = self.Text("", "dim")
        self.error = self.Error()

    def Entered(self, forward: bool) -> None:
        config = AgentConfig.Load(self.wizard.backend.dataDir)
        self.remoteNow = config.mode == SERVER
        self.serverHost = Host(WebUrl(config.managerUrl)) if config.managerUrl else ""
        if forward or (self.tiles.Choice() == ""):
            self.tiles.Pick(OTHER_DEVICE if self.remoteNow else THIS_PC)
        self.error.hide()
        self._Picked(self.tiles.Choice())

    def _Picked(self, choice: str) -> None:
        self.leavesServer.setText(Strings.WHERE_LEAVES_SERVER.format(host=self.serverHost))
        self.leavesServer.setVisible((choice == THIS_PC) and self.remoteNow)
        self.wizard.SyncFooter()

    def _Clicked(self) -> None:
        # leaving the paired server waits for Next: the line saying so has to be read first
        if self.leavesServer.isHidden():
            self.wizard.OnNext()

    def CanNext(self) -> bool:
        return self.tiles.Choice() != ""

    def ShowError(self, text: str) -> None:
        self.error.setText(text)
        self.error.setVisible(text != "")

    def Next(self) -> None:
        self.error.hide()
        if self.tiles.Choice() == THIS_PC:
            self.wizard.UseThisPc()
        else:
            self.wizard.UseOtherDevice()


class FindPage(Page):
    """Looks for a manager on the LAN by itself (the window's Find server), then pairs with what it found."""

    transient = True
    nextText = ""
    retryText = Strings.TRY_AGAIN

    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.Heading(Strings.WHERE_OTHER)
        self.state = self.Text("", "dim")
        self.hint = self.Text(ManagerLink.NOT_FOUND_HINT, "faint")
        self.failed = False

    def Entered(self, forward: bool) -> None:
        self.Search()

    def Search(self) -> None:
        self.failed = False
        self.state.setText(ManagerLink.SEARCHING)
        self.hint.hide()
        self.wizard.Run(ManagerLink.FindServer, self._Found)

    def _Found(self, address, _error: Exception | None) -> None:
        if not address:
            self.Failed(ManagerLink.NOT_FOUND)
            return
        self.wizard.PairWith(address)

    def Failed(self, text: str) -> None:
        """`text` "" when the pairing was cancelled: only Try again shows."""
        self.failed = True
        self.state.setText(text)
        self.state.setVisible(text != "")
        self.hint.setVisible(text != "")
        self.wizard.SyncFooter()

    def RetryShown(self) -> bool:
        return self.failed

    def Retry(self) -> None:
        self.state.show()
        self.Search()


class HasAddressPage(Page):
    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.Heading(Strings.HAS_ADDRESS_HEADING)
        self.tiles = TilePicker([("yes", Strings.HAS_ADDRESS_YES, Strings.HAS_ADDRESS_YES_SUB),
                                 ("no", Strings.HAS_ADDRESS_NO, Strings.HAS_ADDRESS_NO_SUB)],
                                lambda _choice: self.wizard.SyncFooter(), self.wizard.OnNext)
        self.body.addWidget(self.tiles)

    def CanNext(self) -> bool:
        return self.tiles.Choice() != ""

    def Next(self) -> None:
        if self.tiles.Choice() == "yes":
            self.wizard.GoTo("address")
        else:
            self.wizard.PickService()

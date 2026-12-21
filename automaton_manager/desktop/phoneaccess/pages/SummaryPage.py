"""The page phone access opens on once it is set up: the address, how it was set up, the certificate's renewal, and
Change / Turn off / Close."""

from __future__ import annotations

from automaton_manager.desktop.framework.Theme import Repolish
from automaton_manager.desktop.phoneaccess import Strings
from automaton_manager.desktop.phoneaccess.pages.Pages import Link, Page


def SummaryLines(state: dict) -> list[tuple[str, str]]:
    """(text, objectName) per line, from the panel's state (PhonePanel.PanelState)."""
    url = state.get("url", "")
    lines = [(Strings.SUMMARY_ADDRESS.format(url=url), "")]
    expires = state.get("certExpires", "")
    if state.get("renewError"):
        lines.append((Strings.CERT_RENEW_FAILED.format(date=expires), "danger"))
    elif expires:
        lines.append((Strings.CERT_RENEWS.format(date=expires), "dim"))
    return lines


class SummaryPage(Page):
    showBack = False
    showCancel = False
    leftText = Strings.SUMMARY_CHANGE
    retryText = Strings.TURN_OFF
    nextText = Strings.SUMMARY_CLOSE

    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.Heading(Strings.TITLE)
        self.lines = []
        for _line in range(2):
            self.lines.append(self.Text(""))
        self.error = self.Error()

    def Entered(self, forward: bool) -> None:
        shown = SummaryLines(self.wizard.state)
        url = self.wizard.state.get("url", "")
        for index, label in enumerate(self.lines):
            text, objectName = shown[index] if (index < len(shown)) else ("", "")
            if index == 0:
                text = Strings.SUMMARY_ADDRESS.format(url=Link(url, url.rstrip("/"), self.tokens))
            label.setText(text)
            label.setObjectName(objectName)
            label.setVisible(text != "")
            Repolish(label)

    def ShowError(self, text: str) -> None:
        self.error.setText(text)
        self.error.setVisible(text != "")

    def LeftButton(self) -> None:
        self.wizard.GoTo("where")

    def Retry(self) -> None:
        self.wizard.TurnOff()

    def Next(self) -> None:
        self.wizard.accept()

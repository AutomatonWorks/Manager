"""Try it on your phone: a QR code of the hello link (opening it marks the nonce seen, then lands on the dashboard),
the plain address next to it, a line that flips once the phone came by, and how to install the app."""

from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

from automaton_manager.desktop.framework.Theme import Repolish
from automaton_manager.desktop.phoneaccess import Strings
from automaton_manager.desktop.phoneaccess.pages.Pages import Link, NumberedList, Page, Poller
from automaton_manager.desktop.phoneaccess.QrCode import QrCode


def HelloUrl(url: str, nonce: str) -> str:
    return f"{url}api/phone-access/hello/{nonce}"


class PhonePage(Page):
    showCancel = False
    nextText = Strings.DONE

    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.Heading(Strings.PHONE_HEADING)
        self.scanText = self.Text(Strings.PHONE_TEXT, "dim")
        row = QHBoxLayout()
        row.setSpacing(18)
        self.qr = QrCode()
        row.addWidget(self.qr)
        side = QVBoxLayout()
        self.link = QLabel("")
        self.link.setOpenExternalLinks(True)
        side.addWidget(self.link)
        self.seen = QLabel(Strings.PHONE_WAITING)
        self.seen.setObjectName("faint")
        side.addWidget(self.seen)
        side.addStretch(1)
        row.addLayout(side, 1)
        self.body.addLayout(row)
        install = self.Text(Strings.PHONE_INSTALL)
        font = QFont()
        font.setBold(True)
        install.setFont(font)
        self.body.addWidget(NumberedList([Strings.PHONE_ANDROID, Strings.PHONE_IPHONE, Strings.PHONE_BELL]))
        self.error = self.Error()
        self.nonce = ""
        self.poller = Poller(self, lambda: self.wizard.flow.link.NonceSeen(self.nonce), self._Polled)

    def Entered(self, forward: bool) -> None:
        self._ShowSeen(False)
        self.error.hide()
        link = self.wizard.flow.link
        self.scanText.setText(Strings.PHONE_TEXT_REMOTE if link.remote else Strings.PHONE_TEXT)
        self.wizard.Run(lambda: (link.Status(), link.NewNonce()), self._Ready)

    def Left(self) -> None:
        self.poller.Stop()

    def _Ready(self, result, error: Exception | None) -> None:
        if error is not None:
            self.error.setText(str(error))
            self.error.show()
            return
        status, self.nonce = result
        url = status.get("url", "") or self.wizard.flow.url
        self.qr.SetText(HelloUrl(url, self.nonce))
        self.link.setText(Link(url, url.rstrip("/"), self.tokens))
        self.poller.Start()

    def _Polled(self, seen, error: Exception | None) -> None:
        if (error is None) and seen:
            self.poller.Stop()
            self._ShowSeen(True)

    def _ShowSeen(self, seen: bool) -> None:
        self.seen.setText(Strings.PHONE_CONNECTED if seen else Strings.PHONE_WAITING)
        self.seen.setObjectName("noteDone" if seen else "faint")
        Repolish(self.seen)

    def Next(self) -> None:
        self.wizard.Finish()

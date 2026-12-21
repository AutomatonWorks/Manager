"""The own-address page: the https address typed in, four checks run from this PC one after the other (it answers,
its certificate is valid, it is this server, live updates get through), and the address saved once all pass."""

from __future__ import annotations

from automaton_manager.desktop.phoneaccess import NetworkChecks, Strings
from automaton_manager.desktop.phoneaccess.CheckRows import DONE, FAILED, RUNNING, CheckList
from automaton_manager.desktop.phoneaccess.pages.Pages import Fields, Page

CHECK_TEXTS = [Strings.CHECK_ANSWERS, Strings.CHECK_CERTIFICATE, Strings.CHECK_SAME_SERVER,
               Strings.CHECK_LIVE_UPDATES]


class AddressPage(Page):
    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.Heading(Strings.ADDRESS_HEADING)
        fields = Fields()
        _caption, self.field, _suffix = fields.Add("", Strings.ADDRESS_PLACEHOLDER)
        _caption.hide()
        self.field.textChanged.connect(self._Edited)
        self.field.returnPressed.connect(self.wizard.OnNext)
        self.body.addWidget(fields)
        self.invalid = self.Error()
        self.checks = CheckList(CHECK_TEXTS, self.tokens)
        self.body.addWidget(self.checks)
        self.error = self.Error()
        self.url = ""

    def _Edited(self, _text: str) -> None:
        self.invalid.hide()
        self.nextText = Strings.NEXT
        self.wizard.SyncFooter()

    def CanNext(self) -> bool:
        return self.field.text().strip() != ""

    def Next(self) -> None:
        self.url = NetworkChecks.HttpsAddress(self.field.text())
        self.error.hide()
        if self.url == "":
            self.invalid.setText(Strings.ADDRESS_NOT_HTTPS)
            self.invalid.show()
            return
        self.field.setText(self.url)
        self.checks.Reset()
        self._RunCheck(0, "")

    def _Checks(self, nonce: str) -> list:
        url = self.url
        return [lambda: NetworkChecks.CheckAnswers(url), lambda: NetworkChecks.CheckCertificate(url),
                lambda: NetworkChecks.CheckSameServer(url, nonce), lambda: NetworkChecks.CheckLiveUpdates(url)]

    def _RunCheck(self, index: int, nonce: str) -> None:
        row = self.checks.rows[index]
        row.Set(RUNNING)
        link = self.wizard.flow.link

        def Work() -> tuple[str, str]:
            # the "same server" check needs a nonce the service handed out, asked for just before it
            current = link.NewNonce() if (index == 2) else nonce
            return self._Checks(current)[index](), current

        self.wizard.Run(Work, lambda result, error: self._Checked(index, result, error))

    def _Checked(self, index: int, result, error: Exception | None) -> None:
        row = self.checks.rows[index]
        problem, nonce = ("", "") if (result is None) else result
        if error is not None:
            problem = str(error)
        if problem:
            row.Set(FAILED, problem)
            self.nextText = Strings.TRY_AGAIN
            return
        row.Set(DONE)
        if index + 1 < len(self.checks.rows):
            self._RunCheck(index + 1, nonce)
            return
        self.wizard.SaveAddress(self.url, self._SaveFailed)

    def _SaveFailed(self, error: Exception) -> None:
        self.error.setText(str(error))
        self.error.show()
        self.nextText = Strings.TRY_AGAIN

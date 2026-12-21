"""The free-name pages around the setup itself: picking the DNS service, its credentials, and the two problems the
desktop's own checks can find afterwards (the server's port closed, the router blocking the name)."""

from __future__ import annotations

import webbrowser
from urllib.parse import quote_plus

from PySide6.QtWidgets import QHBoxLayout, QPushButton

from automaton_manager.desktop.phoneaccess import Providers, Strings
from automaton_manager.desktop.phoneaccess.NetworkChecks import IsPrivate
from automaton_manager.desktop.phoneaccess.pages.Pages import Fields, Link, NumberedList, Page, TilePicker


class ServicePage(Page):
    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.Text(Strings.SERVICE_INTRO)
        self.reach = self.Text("", "faint")
        self.Heading(Strings.SERVICE_HEADING)
        self.Text(Strings.SERVICE_SUPPORTED, "dim")
        self.tiles = TilePicker([(provider.key, provider.service, provider.tileSub)
                                 for provider in Providers.PROVIDERS.values()], lambda _key: self.wizard.SyncFooter(),
                                self.wizard.OnNext)
        self.tiles.Pick(Providers.MYADDR.key)
        self.body.addWidget(self.tiles)

    def Entered(self, forward: bool) -> None:
        private = IsPrivate(self.wizard.flow.targetIp)
        self.reach.setText(Strings.SERVICE_PRIVATE if private else Strings.SERVICE_PUBLIC)

    def CanNext(self) -> bool:
        return self.tiles.Choice() != ""

    def Next(self) -> None:
        self.wizard.flow.provider = Providers.ByKey(self.tiles.Choice())
        self.wizard.GoTo("credentials")


class CredentialsPage(Page):
    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.heading = self.Heading("")
        self.steps = NumberedList([])
        self.body.addWidget(self.steps)
        fields = Fields()
        self.nameCaption, self.name, self.suffix = fields.Add(Strings.FIELD_ADDRESS)
        self.tokenCaption, self.token, _suffix = fields.Add(Strings.FIELD_TOKEN, Strings.FIELD_PASTE)
        for field in (self.name, self.token):
            field.textChanged.connect(lambda _text: self.wizard.SyncFooter())
            field.returnPressed.connect(self.wizard.OnNext)
        self.body.addWidget(fields)
        self.shown = ""

    def Entered(self, forward: bool) -> None:
        provider = self.wizard.flow.provider
        if provider.key != self.shown:
            self.name.clear()
            self.token.clear()
            self.shown = provider.key
        self.heading.setText(Strings.CREDENTIALS_HEADING.format(service=provider.service))
        site = Link(provider.siteUrl, provider.site, self.tokens)
        links = {key: Link(url, text, self.tokens) for key, url, text in provider.links}
        self.steps.SetItems([provider.openStep.format(site=site)]
                            + [step.format(**links) for step in provider.steps])
        self.name.setPlaceholderText(provider.example)
        self.suffix.setText(provider.suffix)
        for widget in (self.nameCaption, self.name):
            widget.setVisible(provider.asksName)
        self.suffix.setVisible((provider.suffix != "") and provider.asksName)
        self.tokenCaption.setText(provider.tokenLabel)

    def CanNext(self) -> bool:
        nameGiven = (not self.wizard.flow.provider.asksName) or (self.name.text().strip() != "")
        return nameGiven and (self.token.text().strip() != "")

    def Next(self) -> None:
        flow = self.wizard.flow
        # "" for a service that learns the name from the key; the setup reports it back
        flow.name = flow.provider.FullName(self.name.text()) if flow.provider.asksName else ""
        flow.token = self.token.text().strip()
        self.wizard.GoTo("setup")


class PortClosedPage(Page):
    transient = True
    nextText = Strings.CHECK_AGAIN

    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.Heading(Strings.PORT_HEADING)
        self.text = self.Text("")

    def Entered(self, forward: bool) -> None:
        self.text.setText(Strings.PORT_TEXT.format(port=self.wizard.flow.status.get("port", 0)))

    def Next(self) -> None:
        self.wizard.CheckNetwork()


class RouterPage(Page):
    transient = True
    showBack = False
    leftText = Strings.SKIP
    nextText = Strings.CHECK_AGAIN

    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.Heading(Strings.ROUTER_HEADING)
        self.text = self.Text("")
        self.fix = self.Text("")
        self.domain = ""
        search = QPushButton(Strings.ROUTER_SEARCH)
        search.clicked.connect(self._Search)
        row = QHBoxLayout()
        row.addWidget(search)
        row.addStretch(1)
        self.body.addLayout(row)

    def Entered(self, forward: bool) -> None:
        flow = self.wizard.flow
        name = flow.status.get("name", "") or flow.name
        self.domain = Providers.RebindDomain(name, flow.provider)
        self.text.setText(Strings.ROUTER_TEXT.format(name=name))
        self.fix.setText(Strings.ROUTER_FIX.format(domain=self.domain))

    def _Search(self) -> None:
        query = Strings.ROUTER_SEARCH_QUERY.format(domain=self.domain)
        webbrowser.open(f"https://www.google.com/search?q={quote_plus(query)}")

    def Next(self) -> None:
        self.wizard.CheckNetwork()

    def LeftButton(self) -> None:
        self.wizard.GoTo("phone")

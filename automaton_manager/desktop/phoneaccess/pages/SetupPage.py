"""Setting it up: starts the service's setup job, paints its four steps from Status every second, then runs the
desktop's own network row (the wizard's CheckNetwork: the remote server's port, the router's rebind check)."""

from __future__ import annotations

from automaton_manager.desktop.phoneaccess import Strings
from automaton_manager.desktop.phoneaccess.CheckRows import DONE, FAILED, RUNNING, CheckList
from automaton_manager.desktop.phoneaccess.pages.Pages import Page, Poller
from automaton_manager.desktop.phoneaccess.ServiceLink import SetupRunning
from automaton_manager.desktop.phoneaccess.SetupText import STEP_KEYS, RowTexts, StepLine

NETWORK_ROW = len(STEP_KEYS)


class SetupPage(Page):
    retryText = Strings.TRY_AGAIN

    def __init__(self, wizard) -> None:
        super().__init__(wizard)
        self.Heading(Strings.SETUP_HEADING)
        self.checks = CheckList([""] * (NETWORK_ROW + 1), self.tokens)
        self.body.addWidget(self.checks)
        self.error = self.Error()
        self.failed = False
        self.poller = Poller(self, lambda: self.wizard.flow.link.Status(), self._Polled)

    def Entered(self, forward: bool) -> None:
        self._PaintTexts()
        if forward:
            self._Start()

    def Left(self) -> None:
        self.poller.Stop()

    def _PaintTexts(self) -> None:
        flow = self.wizard.flow
        ip = (flow.targetIp if flow.remote else (flow.status.get("ip") or flow.targetIp))
        for row, text in zip(self.checks.rows, RowTexts(flow.provider, flow.name, ip, flow.remote), strict=True):
            row.SetText(text)

    def _Start(self) -> None:
        flow = self.wizard.flow
        self.failed = False
        self.error.hide()
        self.checks.Reset()
        self.wizard.flow.status = {}
        # this PC: "" lets the server follow its own LAN address; a remote server is pointed at its paired address
        ip = flow.targetIp if flow.remote else ""
        self.wizard.Run(lambda: flow.link.StartDdns(flow.provider.key, flow.name, flow.token, ip), self._Started)

    def _Started(self, _result, error: Exception | None) -> None:
        # a setup still running (Back, then Next again) is simply followed
        if (error is not None) and not isinstance(error, SetupRunning):
            self._Fail(str(error))
            return
        self.poller.Start()

    def _Fail(self, text: str) -> None:
        self.failed = True
        self.error.setText(text)
        self.error.setVisible(text != "")
        self.wizard.SyncFooter()

    def _Polled(self, status, error: Exception | None) -> None:
        if error is not None:
            self.poller.Stop()
            self._Fail(str(error))
            return
        flow = self.wizard.flow
        flow.status = status
        flow.name = flow.name or status.get("setup", {}).get("name", "")
        self._PaintTexts()
        steps = {step.get("key"): step for step in status.get("setup", {}).get("steps", [])}
        for row, key in zip(self.checks.rows, STEP_KEYS, strict=False):
            if key in steps:
                row.Set(*StepLine(steps[key], flow.provider, flow.name, flow.remote))
        if status.get("setup", {}).get("running") or (len(steps) < len(STEP_KEYS)):
            return
        self.poller.Stop()
        if any(row.state == FAILED for row in self.checks.rows[:NETWORK_ROW]):
            self._Fail("")
            return
        self.checks.rows[NETWORK_ROW].Set(RUNNING)
        self.wizard.CheckNetwork()

    def NetworkChecked(self, passed: bool) -> None:
        self.checks.rows[NETWORK_ROW].Set(DONE if passed else FAILED)
        self.failed = not passed
        self.wizard.SyncFooter()

    def CanNext(self) -> bool:
        return self.checks.AllDone()

    def RetryShown(self) -> bool:
        return self.failed

    def Retry(self) -> None:
        serviceDone = all(row.state == DONE for row in self.checks.rows[:NETWORK_ROW])
        if not serviceDone:
            self._Start()
            return
        self.failed = False
        self.checks.rows[NETWORK_ROW].Set(RUNNING)
        self.wizard.CheckNetwork()

    def Next(self) -> None:
        self.wizard.GoTo("phone")

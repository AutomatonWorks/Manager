"""The window's Accounts menu (Ultra's gui/mixins/accounts.py): Log in to HoYoLAB, and one submenu per saved account
with its uid and Delete. The login runs the browser capture in a thread behind a small Cancel dialog, then opens
the per-game picker."""

from __future__ import annotations

import logging
import threading

from PySide6.QtWidgets import QDialog, QLabel, QMenu, QMessageBox, QPushButton, QVBoxLayout, QWidget

from automaton_manager.agent.HoyolabAccounts import HoyolabAccounts
from automaton_manager.desktop.hoyolab import HoyolabLogin
from automaton_manager.desktop.hoyolab.AccountPicker import AccountPicker, CenterOver
from automaton_manager.desktop.hoyolab.AccountPreview import PreviewAccount
from automaton_manager.desktop.hoyolab.MainThreadCall import MainThreadCall, Quietly
from automaton_manager.eventcalendar.Games import GAME_LABELS
from automaton_manager.hoyolab.AccountStore import EnabledGames

LOGIN_DIALOG_SIZE = (300, 110)

log = logging.getLogger("automaton_manager.desktop")


def AccountLabel(account: dict) -> str:
    # HoYoLAB's API does not expose the account's email; Ultra named accounts by the nickname of a cached notes
    # card, which this client does not fetch
    nickname = account.get("nickname")
    games = ", ".join(GAME_LABELS.get(game, game) for game in sorted(EnabledGames(account)))
    return f"{nickname or 'HoYoLAB account'} ({games or 'no games enabled'})"


class AccountsMenu:
    def __init__(self, owner: QWidget, store: HoyolabAccounts, menu: QMenu) -> None:
        self.owner = owner
        self.store = store
        self.picker = AccountPicker(owner, store)
        self.mainThread = MainThreadCall(owner)
        self.loginActive = False
        menu.aboutToShow.connect(lambda: self.Rebuild(menu))

    def Rebuild(self, menu: QMenu) -> None:
        menu.clear()
        menu.addAction("Log in to HoYoLAB...", self.Login)
        menu.addSeparator()
        accounts = self.store.Load()
        if not accounts:
            menu.addAction("(no saved accounts)").setEnabled(False)
            return
        for account in accounts:
            ltuid = account.get("ltuid_v2", "?")
            submenu = menu.addMenu(AccountLabel(account))
            submenu.addAction(f"uid {ltuid}").setEnabled(False)
            submenu.addSeparator()
            submenu.addAction("Delete", lambda lt=ltuid: self.Delete(lt))

    def Delete(self, ltuid: str) -> None:
        answer = QMessageBox.question(
            self.owner, "Delete account",
            "Remove this HoYoLAB account and its saved login?\n\n"
            "Any games it was providing notes for will need a new account.")
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.store.Delete(ltuid)
        log.info("Deleted a saved HoYoLAB account.")

    def Login(self) -> None:
        if self.loginActive:
            return
        self.loginActive = True
        cancel = threading.Event()
        dialog = QDialog(self.owner)
        dialog.setWindowTitle("HoYoLAB login")
        dialog.setModal(True)
        layout = QVBoxLayout(dialog)
        status = QLabel("Opening browser...")
        layout.addWidget(status)
        cancelButton = QPushButton("Cancel")
        cancelButton.setObjectName("danger")
        cancelButton.clicked.connect(cancel.set)
        # the X and Esc close the dialog without touching Cancel; the poll loop has no timeout and would keep the
        # login browser open forever
        dialog.finished.connect(lambda _result: cancel.set())
        dialog.finished.connect(dialog.deleteLater)
        layout.addWidget(cancelButton)
        CenterOver(self.owner, dialog, LOGIN_DIALOG_SIZE)

        def Status(message: str) -> None:
            self.mainThread.Soon(lambda: Quietly(lambda: status.setText(message)))

        threading.Thread(target=self._Capture, args=(dialog, cancel, Status), daemon=True).start()

    def _Capture(self, dialog: QDialog, cancel: threading.Event, status) -> None:
        # the message is built here: the exception is gone once the except block ends, long before the main
        # thread runs the call
        try:
            account = HoyolabLogin.CaptureAccount(cancel, status)
        except HoyolabLogin.LoginUnavailable as error:
            message = str(error)
        except Exception as error:
            message = f"Login failed: {error}"
        else:
            self.mainThread.Soon(lambda: self._LoginDone(dialog, account, ""))
            return
        self.mainThread.Soon(lambda: self._LoginDone(dialog, None, message))

    def _LoginDone(self, dialog: QDialog, account: dict | None, error: str) -> None:
        self.loginActive = False
        Quietly(dialog.close)
        if error:
            QMessageBox.information(self.owner, "HoYoLAB login", error)
            return
        if not account:
            return

        def Preview() -> None:
            preview = PreviewAccount(account)
            self.mainThread.Soon(lambda: self.picker.Open(account, preview))

        threading.Thread(target=Preview, daemon=True).start()

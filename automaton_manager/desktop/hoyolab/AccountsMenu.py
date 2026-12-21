"""The window's Accounts menu (Ultra's gui/mixins/accounts.py): Log in to HoYoLAB, and one submenu per saved account,
named as the user named it: its UID (a click copies it), a submenu per bound game with its on/off tick and its UID,
Rename and Delete. The login runs the browser capture in a thread behind a small Cancel dialog, then opens the
per-game picker, which asks for the account's name."""

from __future__ import annotations

import logging
import threading

from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from automaton_manager.agent.accounts.HoyolabAccounts import HoyolabAccounts
from automaton_manager.desktop.hoyolab import HoyolabLogin
from automaton_manager.desktop.hoyolab.AccountPicker import AccountPicker, CenterOver
from automaton_manager.desktop.hoyolab.AccountPreview import PreviewAccount
from automaton_manager.desktop.hoyolab.MainThreadCall import MainThreadCall, Quietly
from automaton_manager.eventcalendar.sources.Games import GAME_KEYS, GAME_LABELS
from automaton_manager.hoyolab.AccountStore import EnabledGames
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

LOGIN_DIALOG_SIZE = (300, 110)

log = logging.getLogger("automaton_manager.desktop")


def AccountLabel(account: dict) -> str:
    """The name the user gave the account; one saved before accounts had names goes by its player's name in the
    first enabled game, else in any game."""
    if account.get("name"):
        return account["name"]
    nicknames = account.get("nicknames") or {}
    enabled = EnabledGames(account)
    ordered = [game for game in GAME_KEYS if game in enabled] + [game for game in GAME_KEYS if game not in enabled]
    return next((nicknames[game] for game in ordered if nicknames.get(game)), "HoYoLAB account")


class StayOpenMenu(QMenu):
    """Ticking a game keeps the menu open, so several can be changed in one go."""

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        action = self.activeAction()
        if (action is not None) and action.isCheckable() and action.isEnabled():
            action.trigger()
            event.accept()
            return
        super().mouseReleaseEvent(event)


def _GameTitle(game: str, enabled: bool) -> str:
    return GAME_LABELS[game] if enabled else f"{GAME_LABELS[game]} (off)"


def _AddUid(menu: QMenu, label: str, uid: str) -> None:
    """A UID line that copies the number when clicked."""
    action = menu.addAction(f"{label} {uid}")
    action.setToolTip("Click to copy")
    action.triggered.connect(lambda _checked=False: QApplication.clipboard().setText(uid))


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
            menu.addMenu(self._AccountMenu(menu, account))

    def _AccountMenu(self, parent: QMenu, account: dict) -> QMenu:
        ltuid = account.get("ltuid_v2", "?")
        submenu = StayOpenMenu(AccountLabel(account), parent)
        _AddUid(submenu, "HoYoLAB UID", ltuid)
        submenu.addSeparator()
        uids = account.get("uids") or {}
        enabled = EnabledGames(account)
        for game in GAME_KEYS:
            if uids.get(game):
                submenu.addMenu(self._GameMenu(submenu, ltuid, game, uids[game], game in enabled))
        submenu.addSeparator()
        submenu.addAction("Rename...", lambda: self.Rename(ltuid, AccountLabel(account)))
        submenu.addAction("Delete", lambda: self.Delete(ltuid))
        return submenu

    def _GameMenu(self, parent: QMenu, ltuid: str, game: str, uid: str, enabled: bool) -> QMenu:
        gameMenu = StayOpenMenu(_GameTitle(game, enabled), parent)
        toggle = gameMenu.addAction("Enabled")
        toggle.setCheckable(True)
        toggle.setChecked(enabled)

        def Toggled(checked: bool) -> None:
            self.SetGame(ltuid, game, checked)
            gameMenu.setTitle(_GameTitle(game, checked))

        toggle.toggled.connect(Toggled)
        _AddUid(gameMenu, "UID", uid)
        return gameMenu

    def Rename(self, ltuid: str, current: str) -> None:
        name, ok = QInputDialog.getText(self.owner, "Rename account", "Account name", text=current)
        if ok and name.strip():
            self.store.SetName(ltuid, name.strip())

    def SetGame(self, ltuid: str, game: str, enabled: bool) -> None:
        if enabled:
            self.store.SetEnabled(ltuid, game)
        else:
            self.store.SetDisabled(ltuid, game)
        log.info("%s %s for a HoYoLAB account.", GAME_LABELS.get(game, game), "on" if enabled else "off", extra=SHOWN_IN_WINDOW)

    def Delete(self, ltuid: str) -> None:
        answer = QMessageBox.question(
            self.owner, "Delete account",
            "Remove this HoYoLAB account and its saved login?\n\n"
            "Any games it was providing notes for will need a new account.")
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.store.Delete(ltuid)
        log.info("Deleted a saved HoYoLAB account.", extra=SHOWN_IN_WINDOW)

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

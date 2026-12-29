"""The per-game account picker shown right after a HoYoLAB login (Ultra's _open_account_picker and
_build_account_card): one card per game the account has, with its header and note lines or the error, and an Add
button. The account needs a name first: no game can be added while it is empty. Games this account already
provides show as Added."""

from __future__ import annotations

import logging

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from automaton_manager.agent.accounts.HoyolabAccounts import AccountsWithGame, HoyolabAccounts
from automaton_manager.eventcalendar.sources.Games import GAME_LABELS
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

NOTE_OBJECT_NAMES = {"done": "noteDone", "warn": "noteWarn", "urgent": "noteUrgent", "error": "noteError"}
MIN_WIDTH = 320
WIDTH_PER_GAME = 300
HEIGHT = 420

log = logging.getLogger("automaton_manager.desktop")


def CenterOver(owner: QWidget, dialog: QWidget, size: tuple[int, int]) -> None:
    """Places a dialog over the middle of the window (Ultra's _center_over_app)."""
    dialog.resize(*size)
    # geometry needs the dialog laid out at least once
    dialog.show()
    x = owner.x() + max(0, (owner.width() - size[0]) // 2)
    y = owner.y() + max(0, (owner.height() - size[1]) // 2)
    dialog.move(x, y)


class AccountPicker:
    def __init__(self, owner: QWidget, store: HoyolabAccounts) -> None:
        self.owner = owner
        self.store = store

    def Open(self, account: dict, preview: dict) -> None:
        self._RenewLogin(account)
        if not preview:
            QMessageBox.information(self.owner, "HoYoLAB login", "No games found on this HoYoLAB account.")
            return
        dialog = QDialog(self.owner)
        dialog.setWindowTitle("Which game(s) from this account?")
        dialog.finished.connect(dialog.deleteLater)
        layout = QVBoxLayout(dialog)
        self.nameField = self._NameField(account, preview)
        layout.addWidget(QLabel("Account name"))
        layout.addWidget(self.nameField)
        layout.addWidget(QLabel("Pick which game(s) on this HoYoLAB account to use.\n"
                                "Dead/errored games can be skipped."))
        row = QHBoxLayout()
        layout.addLayout(row, 1)
        alreadyEnabled = self._AlreadyEnabled(account, preview)
        for game, info in preview.items():
            row.addWidget(self._Card(account, game, info, alreadyEnabled), 1)
        doneButton = QPushButton("Done")
        doneButton.clicked.connect(lambda _checked=False: self._Done(account, dialog))
        layout.addWidget(doneButton)
        CenterOver(self.owner, dialog, (max(MIN_WIDTH, WIDTH_PER_GAME * len(preview)), HEIGHT))

    def _RenewLogin(self, account: dict) -> None:
        try:
            self.store.RenewLogin(account)
        except Exception as error:
            QMessageBox.critical(self.owner, "HoYoLAB login", f"Could not save:\n{error}")

    def _NameField(self, account: dict, preview: dict) -> QLineEdit:
        """Empty for a new account, with the player's name as a hint; a known account keeps its name."""
        saved = next((entry for entry in self.store.Load() if entry.get("ltuid_v2") == account.get("ltuid_v2")),
                     {})
        field = QLineEdit(str(saved.get("name") or ""))
        hint = next((info["nickname"] for info in preview.values() if info.get("nickname")), "")
        field.setPlaceholderText(f"e.g. {hint}" if hint else "e.g. Main account")
        return field

    def _Name(self) -> str:
        return self.nameField.text().strip()

    def _Done(self, account: dict, dialog: QDialog) -> None:
        """A name changed after the games were added still reaches the saved account."""
        ltuid = account.get("ltuid_v2")
        if self._Name() and any(entry.get("ltuid_v2") == ltuid for entry in self.store.Load()):
            self.store.SetName(ltuid, self._Name())
        dialog.accept()

    def _AlreadyEnabled(self, account: dict, preview: dict) -> set[str]:
        """Logging into an already used account again (an expired token) must not offer to add the games it has."""
        ltuid = account.get("ltuid_v2")
        saved = self.store.Load()
        return {game for game in preview
                if any((entry.get("ltuid_v2") == ltuid) and enabled
                       for entry, _uid, enabled in AccountsWithGame(saved, game))}

    def _Card(self, account: dict, game: str, info: dict, alreadyEnabled: set[str]) -> QFrame:
        card = QFrame()
        card.setObjectName("panel")
        layout = QVBoxLayout(card)
        title = QLabel(info["label"])
        bold = QFont()
        bold.setBold(True)
        title.setFont(bold)
        layout.addWidget(title)
        if info["header"]:
            header = QLabel(info["header"])
            header.setObjectName("dim")
            layout.addWidget(header)
        if info["error"]:
            error = QLabel(info["error"])
            error.setObjectName("danger")
            error.setWordWrap(True)
            layout.addWidget(error)
        else:
            for text, level in info["lines"]:
                line = QLabel(text)
                name = NOTE_OBJECT_NAMES.get(level)
                if name:
                    line.setObjectName(name)
                layout.addWidget(line)
        layout.addStretch(1)
        layout.addWidget(self._AddButton(account, game, info, alreadyEnabled))
        return card

    def _AddButton(self, account: dict, game: str, info: dict, alreadyEnabled: set[str]) -> QPushButton:
        if game in alreadyEnabled:
            button = QPushButton("Added")
            button.setEnabled(False)
            return button
        button = QPushButton(f"+ Add {info['label']}")
        button.clicked.connect(lambda _checked=False: self._Add(account, game, info, button))
        button.setEnabled(bool(self._Name()))
        self.nameField.textChanged.connect(
            lambda _text: button.setEnabled(bool(self._Name()) and (button.text() != "Added")))
        return button

    def _Add(self, account: dict, game: str, info: dict, button: QPushButton) -> None:
        try:
            self.store.SetEnabled(account["ltuid_v2"], game, uid=info["uid"], baseAccount=account,
                                  nickname=info.get("nickname"), name=self._Name())
        except Exception as error:
            QMessageBox.critical(self.owner, "HoYoLAB login", f"Could not save:\n{error}")
            return
        button.setText("Added")
        button.setEnabled(False)
        log.info("Added %s from this HoYoLAB account.", GAME_LABELS.get(game, game), extra=SHOWN_IN_WINDOW)

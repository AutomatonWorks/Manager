"""After an automaton is added (Ultra's _offer_existing_account_for): a saved HoYoLAB account that has a game's UID
but is not enabled for it (skipped as "dead" on another automaton, say) is offered for reuse instead of forcing a
fresh login. Ultra asked only about the added automaton's game; the manifest here does not say which game an
automaton plays, so every game no account covers yet is offered."""

from __future__ import annotations

import logging

from PySide6.QtWidgets import QMessageBox, QWidget

from automaton_manager.agent.accounts.HoyolabAccounts import AccountsWithGame, HoyolabAccounts
from automaton_manager.eventcalendar.sources.Games import GAME_LABELS
from automaton_manager.hoyolab.AccountStore import AccountForGame
from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

TITLE = "HoYoLAB account"

log = logging.getLogger("automaton_manager.desktop")


def OfferExistingAccounts(owner: QWidget, store: HoyolabAccounts, automatonName: str) -> None:
    accounts = store.Load()
    for game, label in GAME_LABELS.items():
        if AccountForGame(accounts, game) is not None:
            # already covered
            continue
        candidates = [(account, uid) for account, uid, enabled in AccountsWithGame(accounts, game) if not enabled]
        for account, uid in candidates:
            answer = QMessageBox.question(owner, TITLE, f"A saved HoYoLAB account (uid {uid}) also has {label}.\n"
                                                        f"Use it for {automatonName}?")
            if answer != QMessageBox.StandardButton.Yes:
                continue
            try:
                store.SetEnabled(account["ltuid_v2"], game, uid=uid)
            except Exception as error:
                QMessageBox.critical(owner, TITLE, f"Could not save:\n{error}")
                return
            log.info("Reused a saved HoYoLAB account for %s.", label, extra=SHOWN_IN_WINDOW)
            break

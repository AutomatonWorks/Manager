"""The game-note cards: one per (account, game) pair the client allows (a game it enabled, with a UID), keyed
f"{game}:{uid}". Which ones show is the server's choice, ServerConfig.notesCards ({key: shown}); a pair with no stored
choice shows only when its account is the first one with that game, so adding a second account changes nothing until
the user turns its cards on. Which ones notify is a separate choice, ServerConfig.notesNotify ({key: notify}); a pair
with no stored choice notifies when its card shows. A pair with both off is not fetched.

The browser knows an account by an opaque id (a hash of its ltuid) and a display name, never by its tokens or ltuid.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from automaton_manager.hoyolab.AccountStore import EnabledGames

ACCOUNT_ID_LENGTH = 12


@dataclass(frozen=True)
class NotePair:
    key: str
    game: str
    uid: str
    accountId: str
    accountName: str
    # the in-game nickname the client saw at login, "" when unknown
    nickname: str
    account: dict = field(repr=False, compare=False)

    def Describe(self) -> dict:
        """The pair as the raw result keeps it: no tokens."""
        return {"game": self.game, "uid": self.uid, "account": self.accountId, "accountName": self.accountName,
                "nickname": self.nickname}


def CardKey(game: str, uid: str) -> str:
    return f"{game}:{uid}"


def AccountId(account: dict) -> str:
    return hashlib.sha256(str(account.get("ltuid_v2")).encode("utf-8")).hexdigest()[:ACCOUNT_ID_LENGTH]


def AccountName(account: dict, index: int) -> str:
    """The name the user gave the account, else its first in-game nickname, else "Account N" (N from 1)."""
    if account.get("name"):
        return account["name"]
    nickname = next((name for name in (account.get("nicknames") or {}).values() if name), "")
    return nickname or f"Account {index + 1}"


def AllowedPairs(accounts: list[dict]) -> list[NotePair]:
    """Every pair the clients allow, in account order."""
    pairs = []
    for index, account in enumerate(accounts):
        enabled = EnabledGames(account)
        nicknames = account.get("nicknames") or {}
        for game, uid in (account.get("uids") or {}).items():
            if uid and (game in enabled):
                pairs.append(NotePair(CardKey(game, uid), game, uid, AccountId(account), AccountName(account, index),
                                      nicknames.get(game) or "", account))
    return pairs


def IsShown(pairs: list[NotePair], choices: dict[str, bool]) -> dict[str, bool]:
    """{key: shown} for these pairs: the stored choice, else shown for the first account with that game."""
    firstOfGame: dict[str, str] = {}
    for pair in pairs:
        firstOfGame.setdefault(pair.game, pair.key)
    return {pair.key: choices.get(pair.key, pair.key == firstOfGame[pair.game]) for pair in pairs}


def ShownPairs(pairs: list[NotePair], choices: dict[str, bool]) -> list[NotePair]:
    shown = IsShown(pairs, choices)
    return [pair for pair in pairs if shown[pair.key]]


def IsNotified(pairs: list[NotePair], cardChoices: dict[str, bool], notifyChoices: dict[str, bool]) -> dict[str, bool]:
    """{key: notify} for these pairs: the stored choice, else whether its card shows."""
    shown = IsShown(pairs, cardChoices)
    return {pair.key: notifyChoices.get(pair.key, shown[pair.key]) for pair in pairs}


def OnlyCards(result: dict, keys: set[str]) -> dict:
    """The raw result with these cards alone."""
    return {**result, **{part: {key: value for key, value in result[part].items() if key in keys}
                         for part in ("pairs", "cards", "notes")}}


def OrderCards(cards: list[dict], order: list[str]) -> list[dict]:
    """The cards in the order the user dragged them into; the ones not in it keep their own order after them."""
    position = {key: index for index, key in enumerate(order)}
    return sorted(cards, key=lambda card: position.get(card["key"], len(position)))


def NoteOfAccount(polled: dict, shown: dict, game: str, uid: str) -> dict | None:
    """The note a stage picker reads: the one of the account with this UID, of any polled card, and none when there is
    no such card. Without a UID, the first shown account's."""
    if uid:
        return (polled.get("notes") or {}).get(CardKey(game, uid))
    return next(iter(NotesOfGame(shown, game)), None)


def NotesOfGame(result: dict, game: str) -> list[dict]:
    """The notes of this game's cards in a raw result, in account order."""
    pairs = result.get("pairs") or {}
    return [note for key, note in (result.get("notes") or {}).items() if pairs.get(key, {}).get("game") == game]

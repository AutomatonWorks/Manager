"""Which HoYoLAB accounts each game's Events & Reminders card tracks. The accounts a game may track are the ones a
client allows for it (hoyolab.NoteCards.AllowedPairs: the client always decides over the server); which of them are
on is the server's choice, ServerConfig.calendarAccounts ({game: [account ids]}). A game with no stored choice tracks
its first allowed account, so a second account changes nothing until the user turns it on. Any number may be on,
none included.

A game no account allows (no HoYoLAB login yet) has the calendar's one anonymous account, ANONYMOUS: the calendar
works as it did before accounts, and the state kept under it is handed to the first account that comes (see
AccountMigration).

The Tracking filter (ServerConfig.calendarTracking) narrows the dashboard to one tracked account; a stored account no
game tracks any more reads as every account.

Each game's accounts show in the order the user gave them in Manage (ServerConfig.calendarAccountOrder: {game:
[account ids]}); accounts not in it follow in login order. That order is only how they show: the account a game
tracks by default stays the first one in login order.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from automaton_manager.eventcalendar.sources.Games import GAME_KEYS
from automaton_manager.hoyolab.NoteCards import AllowedPairs

ANONYMOUS = ""
ALL_ACCOUNTS = ""


class AccountNotTracked(ValueError):
    pass


@dataclass(frozen=True)
class CalendarAccount:
    id: str
    name: str
    # the in-game nickname the client saw at login, "" when unknown
    nickname: str
    # the account's note card for this game (NoteCards.CardKey), which keeps its cached nickname and level
    cardKey: str
    # the account's UID in this game, "" for the anonymous account; it tells its server (AccountRegions)
    uid: str

    def Describe(self) -> dict:
        return {"id": self.id, "name": self.name, "nickname": self.nickname}


ANONYMOUS_ACCOUNT = CalendarAccount(ANONYMOUS, "", "", "", "")


@dataclass(frozen=True)
class AccountTracking:
    """One snapshot of the accounts: {game: allowed} and {game: tracked}, both in the user's order, the filter, and
    {game: its first allowed account in login order}."""

    allowed: dict[str, list[CalendarAccount]]
    tracked: dict[str, list[CalendarAccount]]
    filter: str = ALL_ACCOUNTS
    first: dict[str, str] = field(default_factory=dict)

    def Default(self, game: str) -> str:
        """The first allowed account in login order: the one a game with no stored choice tracks, and the heir of
        older state. Reordering the accounts never changes it."""
        return self.first.get(game, ANONYMOUS)

    def Defaults(self) -> dict[str, str]:
        return {game: self.Default(game) for game in GAME_KEYS}

    def Tracked(self, game: str) -> list[CalendarAccount]:
        if not self.allowed.get(game):
            return [ANONYMOUS_ACCOUNT]
        return self.tracked.get(game) or []

    def TrackedIds(self, game: str) -> list[str]:
        return [account.id for account in self.Tracked(game)]

    def TrackedByGame(self) -> dict[str, list[str]]:
        return {game: self.TrackedIds(game) for game in GAME_KEYS}

    def Several(self, game: str) -> bool:
        return len(self.Tracked(game)) > 1

    def SeveralForAGame(self, games: list[str]) -> bool:
        """Some of these games has more than one account. Three accounts with one game each are, in practice, one
        account: until a game has two, the dashboard says nothing about accounts."""
        return any(len(self.allowed.get(game) or []) > 1 for game in games)

    def Check(self, game: str, account: str) -> None:
        if account not in self.TrackedIds(game):
            raise AccountNotTracked(f"account {account!r} is not tracked for {game}")

    def NameOf(self, game: str, account: str) -> str:
        return next((entry.name for entry in self.Tracked(game) if entry.id == account), account)


def _Allowed(accounts: list[dict]) -> dict[str, list[CalendarAccount]]:
    allowed: dict[str, list[CalendarAccount]] = {}
    for pair in AllowedPairs(accounts):
        allowed.setdefault(pair.game, []).append(CalendarAccount(pair.accountId, pair.accountName, pair.nickname,
                                                                 pair.key, pair.uid))
    return allowed


def _EffectiveFilter(tracked: dict[str, list[CalendarAccount]], wanted: str) -> str:
    known = {account.id for accounts in tracked.values() for account in accounts}
    return wanted if (wanted in known) else ALL_ACCOUNTS


def _InOrder(entries: list[CalendarAccount], order: list) -> list[CalendarAccount]:
    """The accounts in the user's order; the ones not in it after them, in login order."""
    position = {account: index for index, account in enumerate(order)}
    return sorted(entries, key=lambda account: position.get(account.id, len(position)))


def Track(accounts: list[dict], choices: dict[str, list], wanted: str = ALL_ACCOUNTS,
          order: dict[str, list] | None = None) -> AccountTracking:
    loginOrder = _Allowed(accounts)
    first = {game: entries[0].id for game, entries in loginOrder.items()}
    allowed = {game: _InOrder(entries, (order or {}).get(game) or []) for game, entries in loginOrder.items()}
    tracked = {}
    for game, entries in allowed.items():
        if game in choices:
            tracked[game] = [account for account in entries if account.id in choices[game]]
        else:
            tracked[game] = [account for account in entries if account.id == first[game]]
    return AccountTracking(allowed, tracked, _EffectiveFilter(tracked, wanted), first)


def NoAccounts() -> AccountTracking:
    return AccountTracking({}, {})


def Reordered(tracking: AccountTracking, game: str, accounts: list[str]) -> list[str]:
    """The new order of a game's accounts, checked: exactly the accounts a client allows for it, each once. Raises
    AccountNotTracked otherwise."""
    allowedIds = [entry.id for entry in tracking.allowed.get(game) or []]
    if sorted(accounts) != sorted(allowedIds):
        raise AccountNotTracked(f"the order of {game} must list each of its accounts once")
    return list(accounts)


def SetTracked(tracking: AccountTracking, choices: dict[str, list], game: str, account: str,
               on: bool) -> dict[str, list]:
    """The new choices once one account of one game is switched; the game's current set is written out first, so
    switching a second account on keeps the default one on. Raises AccountNotTracked for an account the game does
    not allow."""
    allowedIds = [entry.id for entry in tracking.allowed.get(game) or []]
    if account not in allowedIds:
        raise AccountNotTracked(f"no client allows account {account!r} for {game}")
    current = set(tracking.TrackedIds(game))
    current = (current | {account}) if on else (current - {account})
    return {**choices, game: [entry for entry in allowedIds if entry in current]}

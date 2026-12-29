"""This PC's saved HoYoLAB accounts (the client half of Ultra's api/hoyo/accounts.py): each {ltoken_v2, ltuid_v2,
uids: {game: uid}, enabled}. Ultra kept them in plain JSON; here the file is sealed with Windows' DPAPI for the
current user (decided 2026-12-04), so only this Windows user on this PC can read it back. The agent sends the list
to the manager with the ACCOUNTS verb.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from pathlib import Path

from automaton_manager.hoyolab.AccountStore import DedupAccounts, EnabledGames
from automaton_manager.shared.AtomicFile import WriteBytesAtomic

FILE_NAME = "hoyo_accounts.bin"

type Cipher = Callable[[bytes], bytes]

log = logging.getLogger("automaton_manager.agent")

# held across every load, change and save of the file
_lock = threading.RLock()


def _Protect(plain: bytes) -> bytes:
    # imported here: pywin32 is Windows only, and the Linux e2e standalone builds an agent too
    from automaton_manager.agent.windows import Dpapi

    return Dpapi.Protect(plain)


def _Unprotect(sealed: bytes) -> bytes:
    from automaton_manager.agent.windows import Dpapi

    return Dpapi.Unprotect(sealed)


def AccountsWithGame(accounts: list[dict], game: str) -> list[tuple[dict, str, bool]]:
    """Every account with a UID for this game, enabled or not, as (account, uid, enabled)."""
    found = []
    for account in accounts:
        uid = (account.get("uids") or {}).get(game)
        if uid:
            found.append((account, uid, game in EnabledGames(account)))
    return found


class HoyolabAccounts:
    def __init__(self, dataDir: Path, protect: Cipher = _Protect, unprotect: Cipher = _Unprotect) -> None:
        self.path = dataDir / FILE_NAME
        self._protect = protect
        self._unprotect = unprotect

    def Stamp(self) -> tuple[int, int] | None:
        """Changes whenever the file does; None while there is none."""
        try:
            stat = self.path.stat()
        except OSError:
            return None
        return stat.st_mtime_ns, stat.st_size

    def Load(self) -> list[dict]:
        return self.Read()[0]

    def Read(self) -> tuple[list[dict], bool]:
        """The saved accounts, and whether the file was there and readable. An empty list read from the file means
        every account was deleted on purpose; one from a missing or unreadable file does not."""
        if not self.path.is_file():
            return [], False
        try:
            data = json.loads(self._unprotect(self.path.read_bytes()).decode("utf-8"))
        except (OSError, ValueError) as error:
            log.warning("could not read the saved HoYoLAB accounts (%s): log in again", error)
            return [], False
        if not isinstance(data, list):
            return [], False
        return DedupAccounts(data), True

    def _Save(self, accounts: list[dict]) -> None:
        WriteBytesAtomic(self.path, self._protect(json.dumps(accounts).encode("utf-8")))

    def SetEnabled(self, ltuid: str, game: str, uid: str | None = None, baseAccount: dict | None = None,
                   nickname: str | None = None, name: str | None = None) -> None:
        """Marks the game enabled for the account with this ltuid. An account not saved yet (a fresh login) is
        created from baseAccount. `nickname` is the player's name in that game; `name` is the one the user gave
        the account."""
        with _lock:
            accounts = self.Load()
            account = next((entry for entry in accounts if entry.get("ltuid_v2") == ltuid), None)
            if account is None:
                if baseAccount is None:
                    raise ValueError(f"no saved account with ltuid {ltuid!r}")
                # a new account starts with nothing enabled: EnabledGames' fallback for accounts without the key
                # would otherwise turn on every game it has a UID for, not just the one being added
                account = {**baseAccount, "enabled": []}
                accounts.append(account)
            account["enabled"] = sorted(EnabledGames(account) | {game})
            if uid is not None:
                account.setdefault("uids", {})[game] = uid
            if nickname:
                account.setdefault("nicknames", {})[game] = nickname
            if name:
                account["name"] = name
            self._Save(accounts)

    def RenewLogin(self, login: dict) -> None:
        """A fresh login of an account already saved replaces its token; its games and name stay."""
        with _lock:
            accounts = self.Load()
            account = next((entry for entry in accounts if entry.get("ltuid_v2") == login["ltuid_v2"]), None)
            if (account is None) or (account.get("ltoken_v2") == login["ltoken_v2"]):
                return
            account["ltoken_v2"] = login["ltoken_v2"]
            self._Save(accounts)

    def SetName(self, ltuid: str, name: str) -> None:
        """The name the user gave the account, which names it in the window."""
        with _lock:
            accounts = self.Load()
            for account in accounts:
                if account.get("ltuid_v2") == ltuid:
                    account["name"] = name
            self._Save(accounts)

    def SetDisabled(self, ltuid: str, game: str) -> None:
        """Stops using the game from this account; its UID stays, so it can be turned back on."""
        with _lock:
            accounts = self.Load()
            account = next((entry for entry in accounts if entry.get("ltuid_v2") == ltuid), None)
            if account is None:
                raise ValueError(f"no saved account with ltuid {ltuid!r}")
            account["enabled"] = sorted(EnabledGames(account) - {game})
            self._Save(accounts)

    def Delete(self, ltuid: str) -> bool:
        """Removes a saved account and its token. True if one was removed."""
        with _lock:
            accounts = self.Load()
            kept = [account for account in accounts if account.get("ltuid_v2") != ltuid]
            if len(kept) == len(accounts):
                return False
            self._Save(kept)
            return True

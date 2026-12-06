"""The HoYoLAB accounts the agents push (Ultra's api/hoyo/accounts.py and watched._merge_accounts): each
{ltoken_v2, ltuid_v2, uids: {game: uid}, enabled?, nickname?}, kept ENCRYPTED in the SecretStore under one name, so a
login reset (auth.Reset) wipes them with every other credential. Tokens never leave this module except towards
HoYoLAB itself: no route, log or backup carries them.

Each account is tagged with the client that pushed it (_owner). A client's push REPLACES its own set, so removing one
of several accounts on the PC propagates here. A push that would wipe a client's set to zero is refused unless the
client read that empty list from its saved file (`saved`), which is what deleting every account looks like.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from automaton_manager.auth.SecretStore import SecretStore

SECRET_NAME = "hoyolabAccounts"
OWNER_KEY = "_owner"

log = logging.getLogger("automaton_manager.notes")

# the whole load, change and save of the accounts list
_lock = threading.Lock()


def DedupAccounts(accounts: list[dict]) -> list[dict]:
    """Accounts that are the same HoYoLAB user (same ltuid_v2) collapse into one, the last one winning."""
    seen: dict[str, dict] = {}
    for account in accounts or []:
        key = str(account.get("ltuid_v2") or account.get("ltuid") or account.get("nickname") or id(account))
        seen[key] = account
    return list(seen.values())


def EnabledGames(account: dict) -> set[str]:
    """The games of an account the manager may use. An account saved before the per-game opt-in has no "enabled":
    every game HoYoLAB bound to it counts as enabled."""
    if "enabled" in account:
        return set(account["enabled"])
    return set((account.get("uids") or {}).keys())


def AccountForGame(accounts: list[dict], game: str) -> tuple[dict, str] | None:
    """The first account with this game enabled, with its UID."""
    for account in accounts:
        uid = (account.get("uids") or {}).get(game)
        if uid and (game in EnabledGames(account)):
            return account, uid
    return None


class AccountStore:
    def __init__(self, dataDir: Path) -> None:
        self._secrets = SecretStore(dataDir)

    def Load(self) -> list[dict]:
        stored = self._secrets.Get(SECRET_NAME)
        return DedupAccounts(stored) if isinstance(stored, list) else []

    def MergeFromClient(self, clientId: str, accounts: list, saved: bool = False) -> bool:
        """Replaces this client's accounts. True when the stored set changed."""
        with _lock:
            existing = self.Load()
            owned = [account for account in existing if account.get(OWNER_KEY) == clientId]
            if (not accounts) and owned and (not saved):
                # an empty push with no readable file behind it means the local credentials went missing (fresh
                # install, moved folder, another Windows user), not a deliberate delete-all
                log.warning("ignored empty accounts push from %s (had %d account(s) tracked)", clientId, len(owned))
                return False
            kept = [account for account in existing if account.get(OWNER_KEY) != clientId]
            kept += [{**account, OWNER_KEY: clientId} for account in accounts if isinstance(account, dict)]
            merged = DedupAccounts(kept)
            if merged == existing:
                return False
            self._secrets.Set(SECRET_NAME, merged)
            return True

"""Moving the user's done, snooze and reminder state from the item (store version 2, and every backup bundle and Ultra
item written before accounts) to the item's per-account state (version 3), all in this one place.

The rule: an item's older state goes to its game's default account, the first account a client allows for the game
(CalendarAccounts.AccountTracking.Default). With no account allowed yet it goes to ANONYMOUS, the calendar's one
anonymous account, and stays there until a game has a first account: from then on every load hands each item's
ANONYMOUS state to that account, unless the account already has state of its own on the item.
"""

from __future__ import annotations

from automaton_manager.eventcalendar.accounts.CalendarAccounts import ANONYMOUS
from automaton_manager.eventcalendar.items.ItemShape import STATE_DEFAULTS

ACCOUNTS_VERSION = 3


def ItemToAccounts(item: dict, owner: str) -> bool:
    """Moves the state an older item keeps on itself to owner's state; True when there was any."""
    found = {field: item.pop(field) for field in STATE_DEFAULTS if field in item}
    if not found:
        return False
    state = {field: value for field, value in found.items() if value != STATE_DEFAULTS[field]}
    if state:
        item.setdefault("accounts", {}).setdefault(owner, {}).update(state)
    return True


def _ClaimAnonymous(item: dict, owner: str) -> bool:
    accounts = item.get("accounts") or {}
    if (ANONYMOUS not in accounts) or (owner in accounts):
        return False
    accounts[owner] = accounts.pop(ANONYMOUS)
    return True


def Migrate(store: dict, defaults: dict[str, str]) -> bool:
    """Brings a loaded store up to ACCOUNTS_VERSION and hands ANONYMOUS state to first accounts. True when it
    changed anything, so the caller saves it."""
    changed = False
    if store["version"] < ACCOUNTS_VERSION:
        for game, entry in store["games"].items():
            for item in (entry.get("items") or {}).values():
                ItemToAccounts(item, defaults.get(game, ANONYMOUS))
        store["version"] = ACCOUNTS_VERSION
        changed = True
    for game, entry in store["games"].items():
        owner = defaults.get(game, ANONYMOUS)
        if owner == ANONYMOUS:
            continue
        for item in (entry.get("items") or {}).values():
            changed = _ClaimAnonymous(item, owner) or changed
    return changed

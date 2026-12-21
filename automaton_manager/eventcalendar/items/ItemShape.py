"""The shape of one stored calendar item, shared by every module that reads or writes the store.

Items keep Ultra's field names and key formats so Ultra's calendar can be imported as it is. Keys start with the game
("zzz:..."): user items "<game>:file:manual:User<hex>", Ennead items "<game>:<events|challenges>:<id>:<name>",
AutomatonWorks API items "<game>:aw:<kind>:<id>".

What an item is (its window, name, thresholds, the user's edits) is shared by every HoYoLAB account; what the user did
about it (done, snooze, reminder) is kept per account in "accounts": {accountId: state} (see AccountMigration for how
the older per-item state moved there). A user item may be tied to one account (for_account); None is every account
the game tracks.
"""

from __future__ import annotations

from automaton_manager.eventcalendar.timing.Timing import IsRecurring

# "api" is Ennead: the value Ultra stored for it, kept so imported items need no conversion
ORIGIN_ENNEAD = "api"
ORIGIN_AUTOMATONWORKS = "automatonworks"
ORIGIN_USER = "user"
SOURCE_ORIGINS = (ORIGIN_ENNEAD, ORIGIN_AUTOMATONWORKS)

CATEGORIES = ("notice", "challenge", "event", "reminder")
CATEGORY_ORDER = {category: index for index, category in enumerate(CATEGORIES)}
CATEGORY_LABELS = {"notice": "Notices", "challenge": "Challenges", "event": "Events", "reminder": "Reminders"}

DAY = 86400
# a not-done item lingers this long past its end before it drops out of the calendar
PAST_RETENTION_DAYS = 30
# two game patches: past this an ended item is deleted from the store
PRUNE_AFTER_DAYS = 84

# what a source hands over, copied in only when the item is first created
SEED_FIELDS = ("category", "name", "start_time", "end_time", "red_h", "amber_h", "repeat_days", "repeat_monthly_day",
               "days_per_week", "icon", "multiplier")
# the source's own content, kept in "upstream" so an edited item can be reverted and compared field by field
UPSTREAM_FIELDS = ("category", "name", "start_time", "end_time", "multiplier")
DONE_FIELDS = ("done", "done_occurrence", "done_count", "done_week")
# one account's state on one item
STATE_DEFAULTS = {"done": False, "done_occurrence": None, "done_count": 0, "done_week": None,
                  "remind_at": None, "reminder_due_at": None, "snoozed_until": None}

ITEM_DEFAULTS = {
    "key": "", "game": "", "origin": ORIGIN_USER,
    "category": "reminder", "name": "",
    "start_time": None, "end_time": None,
    "red_h": None, "amber_h": None, "lead_h": None,
    "repeat_days": 0, "repeat_monthly_day": 0, "days_per_week": 0,
    "icon": "", "user_edited": False,
    "multiplier": 0,
    "upstream": None,
    # AutomatonWorks API fields given in server time, so a region change can move them (see Merge)
    "server_fields": [],
    # the Ennead item this one duplicates; kept, and shown only while Ennead is switched off for the game
    "superseded_by": None,
    # {accountId: state}, see STATE_DEFAULTS
    "accounts": {},
    # a user item for one account only; None for every account the game tracks
    "for_account": None,
}


def _Fresh(value: object) -> object:
    if isinstance(value, list | dict):
        return type(value)(value)
    return value


def NewItem(**fields) -> dict:
    item = {name: _Fresh(value) for name, value in ITEM_DEFAULTS.items()}
    item.update(fields)
    return item


def GameOfKey(key: str) -> str:
    return key.split(":", 1)[0]


def AccountState(item: dict, account: str) -> dict:
    """One account's state on the item, read only: the defaults where it has none."""
    return {**STATE_DEFAULTS, **(item.get("accounts") or {}).get(account, {})}


def EditState(item: dict, account: str) -> dict:
    """One account's state on the item, created on first use, to change in place."""
    state = item.setdefault("accounts", {}).setdefault(account, {})
    for field, default in STATE_DEFAULTS.items():
        state.setdefault(field, default)
    return state


def ForAccount(item: dict, account: str) -> dict:
    """The item as one account sees it: its shared fields with that account's state on top."""
    shared = {field: value for field, value in item.items() if field != "accounts"}
    return {**shared, **AccountState(item, account)}


def AccountsOf(item: dict, tracked: list[str]) -> list[str]:
    """The tracked accounts the item is for: all of them, or the one a user item is tied to."""
    owner = item.get("for_account")
    return [account for account in tracked if (owner is None) or (owner == account)]


def IsSnoozed(state: dict, now: float) -> bool:
    return (state.get("snoozed_until") or 0) > now


def _Pending(state: dict, now: float) -> bool:
    return IsSnoozed(state, now) or ((state.get("remind_at") or 0) > now)


def IsPrunable(item: dict, now: float, tracked: list[str]) -> bool:
    """tracked: the accounts the game tracks. A snooze or reminder still ahead keeps the item, whichever account it
    belongs to."""
    end = item.get("end_time")
    if (not end) or IsRecurring(item):
        return False
    if any(_Pending(state, now) for state in (item.get("accounts") or {}).values()):
        return False
    accounts = AccountsOf(item, tracked)
    doneByAll = bool(accounts) and all(AccountState(item, account)["done"] for account in accounts)
    if doneByAll and (item.get("origin") == ORIGIN_USER):
        # no source brings a user item back, so it can go the moment it ends
        return end < now
    return end < (now - (PRUNE_AFTER_DAYS * DAY))


def PruneExpired(store: dict, now: float, trackedByGame: dict[str, list[str]]) -> bool:
    dirty = False
    for game, entry in store["games"].items():
        tracked = trackedByGame.get(game, [])
        expired = [key for key, item in entry["items"].items() if IsPrunable(item, now, tracked)]
        for key in expired:
            del entry["items"][key]
        dirty = dirty or bool(expired)
    return dirty

"""The shape of one stored calendar item, shared by every module that reads or writes the store.

Items keep Ultra's field names and key formats so Ultra's calendar can be imported as it is. Keys start with the game
("zzz:..."): user items "<game>:file:manual:User<hex>", Ennead items "<game>:<events|challenges>:<id>:<name>",
AutomatonWorks API items "<game>:aw:<kind>:<id>".
"""

from __future__ import annotations

from automaton_manager.eventcalendar.Timing import IsRecurring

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
SEED_FIELDS = ("category", "name", "start_time", "end_time", "done", "done_occurrence", "red_h", "amber_h",
               "repeat_days", "repeat_monthly_day", "days_per_week", "done_count", "done_week", "icon",
               "multiplier")
# the source's own content, kept in "upstream" so an edited item can be reverted and compared field by field
UPSTREAM_FIELDS = ("category", "name", "start_time", "end_time", "multiplier")
DONE_FIELDS = ("done", "done_occurrence", "done_count", "done_week")

ITEM_DEFAULTS = {
    "key": "", "game": "", "origin": ORIGIN_USER,
    "category": "reminder", "name": "",
    "start_time": None, "end_time": None,
    "done": False, "done_occurrence": None,
    "red_h": None, "amber_h": None, "lead_h": None,
    "repeat_days": 0, "repeat_monthly_day": 0,
    "days_per_week": 0, "done_count": 0, "done_week": None,
    "remind_at": None, "reminder_due_at": None, "snoozed_until": None, "icon": "", "user_edited": False,
    "multiplier": 0,
    "upstream": None,
    # AutomatonWorks API fields given in server time, so a region change can move them (see Merge)
    "server_fields": [],
    # the Ennead item this one duplicates; kept, and shown only while Ennead is switched off for the game
    "superseded_by": None,
}


def NewItem(**fields) -> dict:
    item = {name: (list(value) if isinstance(value, list) else value) for name, value in ITEM_DEFAULTS.items()}
    item.update(fields)
    return item


def GameOfKey(key: str) -> str:
    return key.split(":", 1)[0]


def IsSnoozed(item: dict, now: float) -> bool:
    return (item.get("snoozed_until") or 0) > now


def IsPrunable(item: dict, now: float) -> bool:
    end = item.get("end_time")
    if (not end) or IsRecurring(item):
        return False
    if IsSnoozed(item, now) or ((item.get("remind_at") or 0) > now):
        return False
    if item.get("done") and (item.get("origin") == ORIGIN_USER):
        # no source brings a user item back, so it can go the moment it ends
        return end < now
    return end < (now - (PRUNE_AFTER_DAYS * DAY))


def PruneExpired(store: dict, now: float) -> bool:
    dirty = False
    for game in store["games"].values():
        expired = [key for key, item in game["items"].items() if IsPrunable(item, now)]
        for key in expired:
            del game["items"][key]
        dirty = dirty or bool(expired)
    return dirty

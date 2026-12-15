"""api.ennead.cc's calendar for one game: events and challenges as calendar items, with Genshin's quirks.

Times are returned as Ennead gives them (real instants from Ennead's own account); EnneadTimes places them on the
player's server once, at ingest. The challenges are also kept raw (type, start, end) for HSR's challenge cadence and
for telling which server Ennead's account is on.
"""

from __future__ import annotations

import re

ENNEAD_URLS = {
    "genshin": "https://api.ennead.cc/mihoyo/genshin/calendar",
    "zzz": "https://api.ennead.cc/mihoyo/zenless/calendar",
    "hsr": "https://api.ennead.cc/mihoyo/starrail/calendar",
}
SECTIONS = ("events", "challenges")
RENAMES = {"Abyssal Moon Spire": "Spiral Abyss"}
DAY = 86400

# Genshin: filler shop and lucky-draw events reward Lucky Coins and are dropped
LUCKY_COIN = "Lucky Coin"
# Genshin's card game rewards Lucky Coins too, but is kept, named like the AutomatonWorks API's twin ("TCG: <name>")
# so they pair and one "tcg" filter catches both
TCG_NAMES = re.compile(r"Genius Invokation TCG|Heated Battle Mode|The Forge Realm")
TCG_PREFIX = "TCG: "
# Genshin files this combat challenge under events
STYGIAN = "Stygian Onslaught"
HARD_CHALLENGE_TYPE = "ActTypeHardChallenge"
# "Disturbance Outbreak" is the first 10 days of Stygian Onslaught, shown as its own challenge
STYGIAN_OUTBREAK = "Stygian Onslaught Disturbance Outbreak"
STYGIAN_OUTBREAK_DAYS = 10
# HSR: Ennead names an endgame challenge without its mode ("Fiction Made Truth"); the mode goes in front
HSR_CHALLENGE_MODES = {"ChallengeTypeStory": "Pure Fiction", "ChallengeTypeBoss": "Apocalyptic Shadow",
                       "ChallengeTypeChasm": "Memory of Chaos"}


def _IsTcg(game: str, rawName: str) -> bool:
    return (game == "genshin") and bool(TCG_NAMES.search(rawName))


def _SpecialRewardName(raw: dict) -> str | None:
    reward = raw.get("special_reward")
    return reward.get("name") if isinstance(reward, dict) else None


def _Section(game: str, section: str, raw: dict) -> str | None:
    """The section the item belongs in, or None when it is dropped."""
    if game != "genshin":
        return section
    if _IsTcg(game, raw.get("name", "")):
        return section
    if _SpecialRewardName(raw) == LUCKY_COIN:
        return None
    if (raw.get("name", "") == STYGIAN) or (raw.get("type_name") == HARD_CHALLENGE_TYPE):
        return "challenges"
    return section


def _DisplayName(game: str, rawName: str, typeName: str | None) -> str:
    mode = HSR_CHALLENGE_MODES.get(typeName) if (game == "hsr") else None
    if mode:
        return f"{mode}: {rawName}"
    if _IsTcg(game, rawName):
        return f"{TCG_PREFIX}{rawName}"
    return RENAMES.get(rawName, rawName)


def _Item(game: str, section: str, itemId: object, rawName: str, start: int, end: int,
          typeName: str | None = None) -> dict:
    return {
        "key": f"{game}:{section}:{itemId}:{rawName}",
        "category": "challenge" if (section == "challenges") else "event",
        "name": _DisplayName(game, rawName, typeName),
        "start_time": start,
        "end_time": end,
    }


def ParseItems(game: str, payload: dict) -> list[dict]:
    items = []
    for section in SECTIONS:
        for raw in payload.get(section) or []:
            start, end = raw.get("start_time"), raw.get("end_time")
            # future items Ennead has not dated yet come as 0/0
            if (not start) and (not end):
                continue
            itemSection = _Section(game, section, raw)
            if itemSection is None:
                continue
            rawName = raw.get("name", "")
            items.append(_Item(game, itemSection, raw.get("id"), rawName, start, end, raw.get("type_name")))
            if (game == "genshin") and (rawName == STYGIAN) and start:
                items.append(_Item(game, "challenges", raw.get("id"), STYGIAN_OUTBREAK, start,
                                   start + (STYGIAN_OUTBREAK_DAYS * DAY)))
    return items


def ParseChallenges(payload: dict) -> list[dict]:
    """[{type, name, start_time, end_time}] of the dated challenges, unshifted (only their lengths are used)."""
    return [{"type": raw.get("type_name", ""), "name": raw.get("name", ""), "start_time": raw["start_time"],
             "end_time": raw["end_time"]}
            for raw in payload.get("challenges") or [] if raw.get("start_time") and raw.get("end_time")]

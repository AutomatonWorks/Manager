"""The limited banners in Ennead's calendar, running and announced, as the phases BannerCards shows: one per banner.

Star tiers are 5/4 in Genshin and HSR, "S"/"A" in ZZZ. Times are as Ennead gives them: EnneadTimes places them.
"""

from __future__ import annotations

LISTS = {"genshin": ("characters", "weapons"), "zzz": ("agents", "w_engines"), "hsr": ("characters", "light_cones")}
TIERS = {5: "five", 4: "four", "S": "five", "A": "four"}
ZZZ_LIMITED = ("GACHA_TYPE_CHARACTER_UP", "GACHA_TYPE_WEAPON_UP")
GENSHIN_LIMITED = ("Character Event Wish", "Weapon Event Wish")


def _Featured(items: list[dict] | None) -> dict[str, list[str]]:
    featured: dict[str, list[str]] = {"five": [], "four": []}
    for item in items or []:
        tier = TIERS.get(item.get("rarity", ""))
        if tier and item.get("name"):
            featured[tier].append(item["name"])
    return featured


def _SpecialName(game: str, banner: dict) -> str | None:
    """Genshin's banners apart from the usual ones (Chronicled Wish) go by their own name."""
    name = banner.get("name") or ""
    return None if ((game != "genshin") or name.startswith(GENSHIN_LIMITED)) else name


def ParsePhases(game: str, payload: dict) -> list[dict]:
    characters, weapons = LISTS[game]
    return [{"version": str(banner.get("version") or "").split("~")[0], "name": _SpecialName(game, banner),
             "start_time": banner.get("start_time") or None, "end_time": banner.get("end_time") or None,
             "server_fields": [], "characters": _Featured(banner.get(characters)),
             "weapons": _Featured(banner.get(weapons))}
            for banner in payload.get("banners") or []
            if (game != "zzz") or (banner.get("banner_type") in ZZZ_LIMITED)]

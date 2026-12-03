"""The gacha banners in Ennead's calendar, normalised to one shape for all three games:
{version, end_time, characters: {five, four}, weapons: {five}, special, calendar}.

Only the banners running now are kept: ZZZ says so in its state, Genshin and HSR only through their window. Star
tiers are 5/4 in Genshin and HSR, "S"/"A" in ZZZ.
"""

from __future__ import annotations

HSR_ELEMENTS = {"1": "Physical", "2": "Fire", "4": "Ice", "8": "Lightning", "16": "Wind", "32": "Quantum",
                "64": "Imaginary"}
CHARACTER_KEYS = {"genshin": "characters", "zzz": "agents", "hsr": "characters"}
WEAPON_KEYS = {"genshin": "weapons", "zzz": "w_engines", "hsr": "light_cones"}
ZZZ_RUNNING = "GACHA_STATE_IN_PROGRESS"
ZZZ_ROLES = {"GACHA_TYPE_CHARACTER_UP": "character", "GACHA_TYPE_WEAPON_UP": "weapon"}


def _IsFive(game: str, rarity: object) -> bool:
    return (rarity == "S") if (game == "zzz") else (rarity == 5)


def _IsFour(game: str, rarity: object) -> bool:
    return (rarity == "A") if (game == "zzz") else (rarity == 4)


def _Element(game: str, character: dict) -> str:
    if game == "hsr":
        return HSR_ELEMENTS.get(str(character.get("element", "")), "")
    element = character.get("element", "")
    return "" if (element in (None, "", "unknown")) else element


def _Role(game: str, banner: dict) -> str:
    """"character", "weapon", "special" or "other"."""
    if game == "genshin":
        name = banner.get("name", "")
        if name.startswith("Character Event Wish"):
            return "character"
        if name.startswith("Weapon Event Wish"):
            return "weapon"
        return "special"
    if game == "zzz":
        return ZZZ_ROLES.get(banner.get("banner_type", ""), "other")
    if banner.get(CHARACTER_KEYS["hsr"]):
        return "character"
    if banner.get(WEAPON_KEYS["hsr"]):
        return "weapon"
    return "other"


def _IsRunning(game: str, banner: dict, now: float) -> bool:
    if game == "zzz":
        return banner.get("state") == ZZZ_RUNNING
    start, end = banner.get("start_time"), banner.get("end_time")
    return bool(start and end and (start <= now <= end))


def _Widened(window: tuple, banner: dict) -> tuple:
    """A phase's (start, end): the first start wins, the earliest end wins."""
    start, end = window
    bannerEnd = banner.get("end_time")
    start = start or banner.get("start_time")
    if end is None:
        end = bannerEnd
    elif bannerEnd:
        end = min(end, bannerEnd)
    return start, end


class _Collector:
    def __init__(self, game: str) -> None:
        self.game = game
        self.version = ""
        # (banner end, names): banners running through both phases surface first
        self.fiveCharacterGroups: list[tuple[float, list[dict]]] = []
        self.fourNames: list[str] = []
        self.fiveWeaponGroups: list[tuple[float, list[str]]] = []
        self.special: dict | None = None
        self.specialStart = None
        self.characterWindow = (None, None)
        self.weaponWindow = (None, None)

    def Add(self, banner: dict) -> None:
        self.version = self.version or str(banner.get("version") or "")
        role = _Role(self.game, banner)
        if role == "character":
            self.characterWindow = _Widened(self.characterWindow, banner)
            self._AddCharacters(banner)
        elif role == "weapon":
            self.weaponWindow = _Widened(self.weaponWindow, banner)
            self._AddWeapons(banner)
        elif role == "special":
            self._SetSpecial(banner)

    def _AddCharacters(self, banner: dict) -> None:
        five = []
        for character in banner.get(CHARACTER_KEYS[self.game]) or []:
            name = character.get("name", "")
            if _IsFive(self.game, character.get("rarity")):
                five.append({"name": name, "element": _Element(self.game, character)})
            elif _IsFour(self.game, character.get("rarity")) and name and (name not in self.fourNames):
                self.fourNames.append(name)
        if five:
            self.fiveCharacterGroups.append((banner.get("end_time") or 0, five))

    def _AddWeapons(self, banner: dict) -> None:
        seen = {name for _, group in self.fiveWeaponGroups for name in group}
        five = []
        for weapon in banner.get(WEAPON_KEYS[self.game]) or []:
            name = weapon.get("name", "")
            if _IsFive(self.game, weapon.get("rarity")) and name and (name not in seen):
                seen.add(name)
                five.append(name)
        if five:
            self.fiveWeaponGroups.append((banner.get("end_time") or 0, five))

    def _SetSpecial(self, banner: dict) -> None:
        self.specialStart = banner.get("start_time")
        self.special = {
            "name": banner.get("name", ""),
            "end_time": banner.get("end_time"),
            "characters": [{"name": character.get("name", ""), "element": _Element(self.game, character)}
                           for character in banner.get(CHARACTER_KEYS[self.game]) or []
                           if _IsFive(self.game, character.get("rarity"))],
            "weapons": [weapon.get("name", "") for weapon in banner.get(WEAPON_KEYS[self.game]) or []
                        if _IsFive(self.game, weapon.get("rarity")) and weapon.get("name")],
        }

    def CalendarSpans(self) -> list[dict]:
        """Character and weapon usually share one window, collapsed into one span; the special banner is its own."""
        characterStart, characterEnd = self.characterWindow
        weaponStart, weaponEnd = self.weaponWindow
        spans = []
        mainStart = characterStart or weaponStart
        mainEnd = characterEnd or weaponEnd
        if mainStart and mainEnd:
            spans.append({"name": "Limited banner", "start_time": mainStart, "end_time": mainEnd})
        if weaponStart and weaponEnd and ((weaponStart, weaponEnd) != (characterStart, characterEnd)):
            spans.append({"name": "Weapon banner", "start_time": weaponStart, "end_time": weaponEnd})
        if self.special and self.specialStart and self.special.get("end_time"):
            spans.append({"name": self.special["name"] or "Special", "start_time": self.specialStart,
                          "end_time": self.special["end_time"]})
        return spans

    def Result(self) -> dict | None:
        fiveCharacters = [character for _, group in sorted(self.fiveCharacterGroups, key=lambda pair: pair[0],
                                                             reverse=True) for character in group]
        fiveWeapons = [name for _, group in sorted(self.fiveWeaponGroups, key=lambda pair: pair[0], reverse=True)
                       for name in group]
        if not (fiveCharacters or self.fourNames or fiveWeapons or self.special):
            return None
        return {"version": self.version,
                "end_time": self.characterWindow[1] or self.weaponWindow[1],
                "characters": {"five": fiveCharacters, "four": self.fourNames},
                "weapons": {"five": fiveWeapons},
                "special": self.special,
                "calendar": self.CalendarSpans()}


def ParseBanners(game: str, payload: dict, now: float) -> dict | None:
    collector = _Collector(game)
    for banner in payload.get("banners") or []:
        if _IsRunning(game, banner, now):
            collector.Add(banner)
    return collector.Result()

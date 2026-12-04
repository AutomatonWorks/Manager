"""The HoYoLAB side of each game (Ultra's api/hoyo/games.py): its notes endpoint, the server a UID plays on and that
server's fixed UTC offset. The labels are eventcalendar.Games'."""

from __future__ import annotations

GAME_ID_MAP = {2: "genshin", 6: "hsr", 8: "zzz"}

GAMES = {
    "genshin": {
        "baseUrl": "https://bbs-api-os.hoyolab.com/game_record/genshin/api/dailyNote",
        "servers": {"1": "cn_gf01", "2": "cn_gf01", "3": "cn_gf01", "5": "cn_qd01",
                    "6": "os_usa", "7": "os_euro", "8": "os_asia", "9": "os_cht"},
        # from the right: 10-digit Asia UIDs are "18" + 8 digits
        "uidDigit": -9,
    },
    "hsr": {
        "baseUrl": "https://bbs-api-os.hoyolab.com/game_record/hkrpg/api/note",
        "servers": {"1": "prod_gf_cn", "2": "prod_gf_cn", "5": "prod_qd_cn",
                    "6": "prod_official_usa", "7": "prod_official_eur",
                    "8": "prod_official_asia", "9": "prod_official_cht"},
        "uidDigit": -9,
    },
    "zzz": {
        "baseUrl": "https://sg-act-nap-api.hoyolab.com/event/game_record_zzz/api/zzz/note",
        "servers": {"0": "prod_gf_us", "3": "prod_gf_jp", "5": "prod_gf_eu", "7": "prod_gf_sg"},
        # "10"/"13"/"15"/"17" + 8 digits: the 2nd from the left
        "uidDigit": 1,
    },
}

# resets happen at 04:00 server time, weekly on Monday; no daylight saving
SERVER_UTC_OFFSETS = {
    "os_usa": -5, "os_euro": 1, "os_asia": 8, "os_cht": 8,
    # China is refused for notes, but still UTC+8 for the reset warnings
    "cn_gf01": 8, "cn_qd01": 8,
    "prod_official_usa": -5, "prod_official_eur": 1,
    "prod_official_asia": 8, "prod_official_cht": 8,
    "prod_gf_cn": 8, "prod_qd_cn": 8,
    "prod_gf_us": -5, "prod_gf_eu": 1, "prod_gf_jp": 8, "prod_gf_sg": 8,
}

# China accounts live on miyoushe; the overseas API cannot serve them
CN_SERVERS = frozenset({"cn_gf01", "cn_qd01", "prod_gf_cn", "prod_qd_cn"})
REGION_NOT_SUPPORTED = "account region not supported (China)"
ZZZ_CN_UID_LENGTH = 8


def ServerFor(game: str, uid: str | None) -> str | None:
    """The HoYoLAB server this UID plays on, or None if it cannot tell."""
    entry = GAMES.get(game)
    if (not entry) or (not uid):
        return None
    uid = str(uid)
    if (game == "zzz") and (len(uid) == ZZZ_CN_UID_LENGTH):
        return "prod_gf_cn"
    try:
        digit = uid[entry["uidDigit"]]
    except IndexError:
        return None
    return entry["servers"].get(digit)


def RegionProblem(game: str, uid: str | None) -> str | None:
    """Why notes cannot be fetched for this UID, or None when they can."""
    server = ServerFor(game, uid)
    if server is None:
        return f"unrecognized region for UID {uid!r}"
    if server in CN_SERVERS:
        return REGION_NOT_SUPPORTED
    return None


def ServerUtcOffset(game: str, uid: str | None) -> int | None:
    return SERVER_UTC_OFFSETS.get(ServerFor(game, uid))

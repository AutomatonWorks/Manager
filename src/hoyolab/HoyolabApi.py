"""HoYoLAB's real-time notes over HTTP (the request half of Ultra's api/hoyo/notes.py): the DS-signed GET every call
uses, one game's note, and the record cards (nickname, level, region per bound game). Plain urllib, like the push
sender; the tests swap HoyolabApi.getJson for a fake and never reach the network."""

from __future__ import annotations

import hashlib
import json
import random
import string
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from automaton_manager.hoyolab.GameServers import GAME_ID_MAP, GAMES, RegionProblem, ServerFor

DS_SALT = "6s25p5ox5y14umn1p61aqyyvbvvl3lrt"
CARDS_URL = "https://bbs-api-os.hoyolab.com/game_record/card/wapi/getGameRecordCard"
REQUEST_TIMEOUT_SECONDS = 8
# the account hides its Real-Time Notes from the API
RETCODE_NOT_PUBLIC = 10102
NOT_PUBLIC_MESSAGE = ("This account's data is not public. Turn on Real-Time Notes in HoYoLAB "
                      "(Battle Chronicle settings).")
_USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 11; SAMSUNG SM-G973U) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "SamsungBrowser/14.2 Chrome/87.0.4280.141 Mobile Safari/537.36"
)

# (url, params, ltoken, ltuid) -> the decoded JSON body
type GetJson = Callable[[str, dict, str, str], dict]


def _GenerateDs() -> str:
    salt = "".join(random.choices(string.ascii_letters, k=6))
    stamp = int(time.time())
    digest = hashlib.md5(f"salt={DS_SALT}&t={stamp}&r={salt}".encode()).hexdigest()
    return f"{stamp},{salt},{digest}"


def _Headers(ltoken: str, ltuid: str) -> dict:
    return {
        "User-Agent": _USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.5",
        "x-rpc-client_type": "5",
        "x-rpc-app_version": "1.5.0",
        "x-rpc-language": "en-us",
        "Origin": "https://act.hoyolab.com",
        "Referer": "https://act.hoyolab.com/",
        "Cookie": f"ltoken_v2={ltoken}; ltuid_v2={ltuid}",
        "DS": _GenerateDs(),
    }


def GetJsonOverHttp(url: str, params: dict, ltoken: str, ltuid: str) -> dict:
    request = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}", headers=_Headers(ltoken, ltuid))
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


@dataclass(frozen=True)
class HoyolabApi:
    getJson: GetJson = GetJsonOverHttp

    def RawNote(self, game: str, uid: str, account: dict) -> dict:
        """The untouched {retcode, message, data} envelope. A UID no request could succeed for raises ValueError."""
        problem = RegionProblem(game, uid)
        if problem:
            raise ValueError(problem)
        params = {"server": ServerFor(game, uid), "role_id": uid}
        return self.getJson(GAMES[game]["baseUrl"], params, account.get("ltoken_v2"), account.get("ltuid_v2"))

    def Note(self, game: str, uid: str, account: dict) -> dict:
        payload = self.RawNote(game, uid, account)
        retcode = payload.get("retcode")
        if retcode == RETCODE_NOT_PUBLIC:
            raise RuntimeError(NOT_PUBLIC_MESSAGE)
        if retcode != 0:
            raise RuntimeError(f"HoYoLAB error {retcode}: {payload.get('message')}")
        return payload["data"]

    def RecordCards(self, account: dict) -> dict[str, dict]:
        """Nickname, level and region per bound game, keyed by game."""
        ltuid = account.get("ltuid_v2")
        payload = self.getJson(CARDS_URL, {"uid": ltuid}, account.get("ltoken_v2"), ltuid)
        if payload.get("retcode") != 0:
            return {}
        cards = {}
        for entry in payload["data"]["list"]:
            game = GAME_ID_MAP.get(entry["game_id"])
            if game:
                cards[game] = entry
        return cards

"""An invented HoYoLAB for the tests: notes and record cards per game, answered through HoyolabApi.getJson, with every
call counted. UIDs, tokens and nicknames are made up; nothing here comes from a real account."""

from __future__ import annotations

from automaton_manager.hoyolab.GameServers import GAMES
from automaton_manager.hoyolab.HoyolabApi import CARDS_URL, HoyolabApi

# region digits valid for each game's scheme: 7 = Europe for Genshin and HSR, "15" = Europe for ZZZ
GENSHIN_UID = "700000001"
HSR_UID = "700000002"
ZZZ_UID = "1500000003"
LTUID = "100000009"
LTOKEN = "invented-ltoken-v2"
ACCOUNT = {"ltoken_v2": LTOKEN, "ltuid_v2": LTUID, "nickname": "Tester",
           "uids": {"genshin": GENSHIN_UID, "hsr": HSR_UID, "zzz": ZZZ_UID}}
GAME_IDS = {"genshin": 2, "hsr": 6, "zzz": 8}
UIDS = {"genshin": GENSHIN_UID, "hsr": HSR_UID, "zzz": ZZZ_UID}


def CardOf(game: str) -> str:
    """The note-card key of ACCOUNT's card for this game."""
    return f"{game}:{UIDS[game]}"


def OneCardResult(game: str, note: dict) -> dict:
    """A poll result holding one card of this game, with this {"data"} / {"error"} / {"data", "stale"} note."""
    pair = {"game": game, "uid": UIDS[game], "account": "a1", "accountName": "Tester", "nickname": ""}
    return {"pairs": {CardOf(game): pair}, "notes": {CardOf(game): note}}


def GenshinNote(**changes) -> dict:
    note = {"current_resin": 100, "max_resin": 200, "resin_recovery_time": 9000, "finished_task_num": 4,
            "total_task_num": 4, "is_extra_task_reward_received": True, "remain_resin_discount_num": 3,
            "expeditions": [], "current_expedition_num": 0, "current_home_coin": 10, "max_home_coin": 2400,
            "home_coin_recovery_time": 90000}
    note.update(changes)
    return note


def HsrNote(**changes) -> dict:
    note = {"current_stamina": 50, "max_stamina": 300, "stamina_recover_time": 90000,
            "current_reserve_stamina": 100, "current_train_score": 500, "max_train_score": 500,
            "current_rogue_score": 0, "max_rogue_score": 14000, "weekly_cocoon_cnt": 3}
    note.update(changes)
    return note


def ZzzNote(restore: int = 40000, current: int = 100, **changes) -> dict:
    note = {"energy": {"restore": restore, "progress": {"current": current, "max": 240}},
            "vitality": {"current": 400, "max": 400}, "card_sign": "CardSignDone",
            "vhs_sale": {"sale_state": "SaleStateDoing"}}
    note.update(changes)
    return note


class FakeHoyolab:
    """notes[game] is the note's data, an Exception to raise, or a function returning either when asked; a game
    missing from it answers retcode -1."""

    def __init__(self, notes: dict | None = None, cards: dict | None = None) -> None:
        self.notes: dict = notes if (notes is not None) else {}
        self.cards: dict = cards if (cards is not None) else {}
        self.calls: list[tuple[str, dict, str, str]] = []

    def _GetJson(self, url: str, params: dict, ltoken: str, ltuid: str) -> dict:
        self.calls.append((url, dict(params), ltoken, ltuid))
        if url == CARDS_URL:
            entries = [{"game_id": GAME_IDS[game], **card} for game, card in self.cards.items()]
            return {"retcode": 0, "message": "OK", "data": {"list": entries}}
        game = next(key for key, entry in GAMES.items() if entry["baseUrl"] == url)
        answer = self.notes.get(game)
        if callable(answer):
            answer = answer()
        if isinstance(answer, Exception):
            raise answer
        if answer is None:
            return {"retcode": -1, "message": "invented failure", "data": None}
        return {"retcode": 0, "message": "OK", "data": dict(answer)}

    def Api(self) -> HoyolabApi:
        return HoyolabApi(getJson=self._GetJson)

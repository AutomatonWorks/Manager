"""What one freshly logged-in account has per game (Ultra's preview_account): its card header and note lines, or the
error, so the picker shows what is alive before the user adds it. Ignores enabled state and other accounts."""

from __future__ import annotations

from automaton_manager.eventcalendar.sources.Games import GAME_LABELS
from automaton_manager.hoyolab.HoyolabApi import HoyolabApi
from automaton_manager.hoyolab.NoteLines import FormatLines
from automaton_manager.hoyolab.NotesPayload import CardHeader


def PreviewAccount(account: dict, api: HoyolabApi | None = None) -> dict[str, dict]:
    api = HoyolabApi() if (api is None) else api
    try:
        cards = api.RecordCards(account)
    except Exception:
        cards = {}
    preview = {}
    for game, uid in (account.get("uids") or {}).items():
        if not uid:
            continue
        try:
            lines, error = FormatLines(game, api.Note(game, uid, account), uid), None
        except Exception as problem:
            lines, error = [], str(problem)
        card = cards.get(game, {})
        preview[game] = {"label": GAME_LABELS.get(game, game), "header": CardHeader(card),
                         "lines": lines, "error": error, "uid": uid, "nickname": card.get("nickname")}
    return preview

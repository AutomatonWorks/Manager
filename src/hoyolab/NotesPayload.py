"""The /api/notes payload built from a raw fetch result (format_payload, card_header and stale_label of Ultra's
api/hoyo/notes.py)."""

from __future__ import annotations

import time
from datetime import datetime

from automaton_manager.hoyolab.NoteLines import FormatLines


def CardHeader(card: dict) -> str:
    """'Nickname LvNN - Region Server'. HoYoLAB's region_name is inconsistent across games ("Europe Server" for
    Genshin, plain "Europe" for ZZZ), so "Server" is always appended, and the join is always a plain hyphen."""
    if not card:
        return ""
    nickname, level = card.get("nickname", "?"), card.get("level", "?")
    region = (card.get("region_name") or "").strip()
    if region and (not region.lower().endswith(" server")):
        region += " Server"
    header = f"{nickname} Lv{level}"
    if region:
        header += f" - {region}"
    return header


def StaleLabel(epoch: float, now: float | None = None) -> str:
    """When cached notes were fetched: 'HH:MM', with the weekday if not today."""
    fetched = datetime.fromtimestamp(epoch)
    today = datetime.fromtimestamp(time.time() if (now is None) else now).date()
    if fetched.date() == today:
        return fetched.strftime("%H:%M")
    return fetched.strftime("%a %H:%M")


def FormatPayload(result: dict, games: list[str], thresholds: dict, labels: dict[str, str],
                  now: float | None = None) -> dict:
    """{"cards": [{key, game, label, account, accountName, header, error, lines: [{text, level}], stale?}],
    "accounts"}: the result's cards of these games, in this game order and each game's in account order."""
    pairs = result.get("pairs", {})
    cards = result.get("cards", {})
    notes = result.get("notes", {})
    entries = []
    for game in games:
        for key, pair in pairs.items():
            if (pair["game"] == game) and (key in notes):
                entries.append(_Entry(key, pair, notes[key], cards.get(key, {}), thresholds, labels, now))
    return {"cards": entries, "accounts": result.get("accounts", 0)}


def _Entry(key: str, pair: dict, note: dict, card: dict, thresholds: dict, labels: dict[str, str],
           now: float | None) -> dict:
    game = pair["game"]
    entry = {"key": key, "game": game, "label": labels.get(game, game), "account": pair["account"],
             "accountName": pair["accountName"], "header": CardHeader(card)}
    if "error" in note:
        entry["error"] = note["error"]
        entry["lines"] = []
        return entry
    entry["error"] = None
    entry["lines"] = [{"text": text, "level": level}
                      for text, level in FormatLines(game, note["data"], pair["uid"], thresholds, now)]
    if "stale" in note:
        entry["stale"] = StaleLabel(note["stale"], now)
    return entry

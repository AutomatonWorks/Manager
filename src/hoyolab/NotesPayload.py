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
    """{"games": [{key, label, header, error, lines: [{text, level}], stale?}], "accounts", "missing"}."""
    cards = result.get("cards", {})
    notes = result.get("notes", {})
    uids = result.get("uids", {})
    entries = []
    for game in games:
        note = notes.get(game, {})
        entry = {"key": game, "label": labels.get(game, game), "header": CardHeader(cards.get(game, {}))}
        if "error" in note:
            entry["error"] = note["error"]
            entry["lines"] = []
        else:
            entry["error"] = None
            entry["lines"] = [{"text": text, "level": level}
                              for text, level in FormatLines(game, note["data"], uids.get(game), thresholds, now)]
            if "stale" in note:
                entry["stale"] = StaleLabel(note["stale"], now)
        entries.append(entry)
    return {"games": entries, "accounts": result.get("accounts", 0), "missing": result.get("missing", [])}

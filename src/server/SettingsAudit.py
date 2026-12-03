"""The manager's own record of every settings change it sent (settings_audit.jsonl in the data folder, one JSON
object per line): when, which PC, which automaton and account, the values asked for and what the automaton
answered. The automaton keeps its own record too, with the old values."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

FILE_NAME = "settings_audit.jsonl"
_lock = threading.Lock()


def RecordWrite(dataDir: Path, clientId: str, automaton: str, request: dict, reply: dict) -> None:
    entry = {"at": time.time(), "client": clientId, "automaton": automaton, "account": request.get("account"),
             "values": request.get("values"), "ok": bool(reply.get("ok")),
             "applied": reply.get("applied"), "error": reply.get("error")}
    dataDir.mkdir(parents=True, exist_ok=True)
    with _lock, (dataDir / FILE_NAME).open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")


def ReadAll(dataDir: Path) -> list[dict]:
    path = dataDir / FILE_NAME
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

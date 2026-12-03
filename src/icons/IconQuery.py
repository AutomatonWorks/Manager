"""Reads from the library: the packs, the names in one pack, a word search, and one icon with its alias chain resolved."""

from __future__ import annotations

import json
import re
import sqlite3
import zlib
from pathlib import Path

from automaton_manager.icons import IconStore

MAX_ALIAS_DEPTH = 8


def Collections(root: Path) -> dict:
    with IconStore.Connect(root) as db:
        return {prefix: json.loads(info) for prefix, info in db.execute("SELECT prefix, info FROM packs")}


def PackNames(root: Path, prefix: str) -> list[str]:
    with IconStore.Connect(root) as db:
        rows = db.execute("SELECT name FROM names WHERE prefix = ? AND listed = 1 ORDER BY pos", (prefix,))
        return [name for (name,) in rows]


def Search(root: Path, query: str, limit: int, prefix: str = "") -> list[str]:
    """Every word of the query has to appear in the name (or, for an emoji, its Unicode name); the shortest names
    come first, which puts the plain "home" ahead of "home-variant-outline"."""
    words = re.findall(r"[a-z0-9]+", query.lower())
    if not words:
        return []
    sql = "SELECT prefix, name FROM names WHERE listed = 1" + (" AND label LIKE ?" * len(words))
    args: list = [f"%{word}%" for word in words]
    if prefix:
        sql += " AND prefix = ?"
        args.append(prefix)
    sql += " ORDER BY length(label), label LIMIT ?"
    args.append(limit)
    with IconStore.Connect(root) as db:
        return [f"{found}:{name}" for found, name in db.execute(sql, args)]


def _Combine(parent: dict, own: dict) -> dict:
    """An alias adds to its parent: rotations sum, flips cancel out, every other property overrides."""
    merged = {**parent, **{key: value for key, value in own.items() if key not in ("parent", "rotate", "hFlip", "vFlip")}}
    merged["rotate"] = (parent.get("rotate", 0) + own.get("rotate", 0)) % 4
    merged["hFlip"] = bool(parent.get("hFlip", False)) != bool(own.get("hFlip", False))
    merged["vFlip"] = bool(parent.get("vFlip", False)) != bool(own.get("vFlip", False))
    return merged


def _Resolve(db: sqlite3.Connection, prefix: str, name: str, depth: int) -> dict | None:
    row = db.execute("SELECT chunk, alias FROM names WHERE prefix = ? AND name = ?", (prefix, name)).fetchone()
    if (row is None) or (depth > MAX_ALIAS_DEPTH):
        return None
    chunk, alias = row
    if (alias is None) and (chunk is None):   # an emoji: a name only, drawn by the browser's font
        return None
    if alias is not None:
        own = json.loads(alias)
        parent = _Resolve(db, prefix, own["parent"], depth + 1)
        return None if (parent is None) else _Combine(parent, own)
    blob = db.execute("SELECT data FROM chunks WHERE prefix = ? AND n = ?", (prefix, chunk)).fetchone()[0]
    return json.loads(zlib.decompress(blob))[name]


def LoadIcon(root: Path, prefix: str, name: str) -> tuple[dict, tuple[int | None, int | None]] | None:
    """The icon's own data (aliases merged into their parents) and the pack's default size, or None if unknown."""
    with IconStore.Connect(root) as db:
        icon = _Resolve(db, prefix, name, 0)
        if icon is None:
            return None
        size = db.execute("SELECT width, height FROM packs WHERE prefix = ?", (prefix,)).fetchone()
    return icon, (size[0], size[1])

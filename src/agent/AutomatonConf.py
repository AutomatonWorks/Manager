"""The values the agent reads from an automaton's own conf (`<dataDir>/<app>.conf`, [General]): game_exe, the game it
launches, launchMode, the mode a plain start runs, and show_report, its end-report popup, which a plain start mutes
(ReportMute). Neither the manifest nor the remote API carries them."""

from __future__ import annotations

import configparser
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from automaton_manager.agent.LocalAutomatons import LocalAutomaton

SECTION = "General"
UTF8_BOM = b"\xef\xbb\xbf"


def ConfPath(automaton: LocalAutomaton) -> Path | None:
    """The automaton's conf, named after its app; None without a manifest to name it."""
    if automaton.manifest is None:
        return None
    return automaton.dataDir / f"{automaton.manifest.app}.conf"


def General(automaton: LocalAutomaton, key: str, default: str = "") -> str:
    """[General] `key` of the automaton's conf, or `default` when it has none (or no conf)."""
    path = ConfPath(automaton)
    if path is None:
        return default
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read(path, encoding="utf-8-sig")
    except (configparser.Error, UnicodeDecodeError):
        return default
    return parser.get(SECTION, key, fallback=default).strip()


def WriteGeneral(path: Path, key: str, value: str) -> None:
    """Sets [General] `key` in place (Ultra's ini_write, the Win32 profile API): every other line, the BOM and the
    line endings stay as they are. A missing key goes at the end of the section, a missing section at the end."""
    raw = path.read_bytes()
    bom = UTF8_BOM if raw.startswith(UTF8_BOM) else b""
    text = raw[len(bom):].decode("utf-8")
    newline = "\r\n" if ("\r\n" in text) else "\n"
    lines = text.splitlines()
    entry = f"{key}={value}"
    start = _SectionStart(lines)
    if start is None:
        lines += [f"[{SECTION}]", entry]
    else:
        end = _SectionEnd(lines, start)
        keyLine = _KeyLine(lines, start, end, key)
        if keyLine is None:
            # after the section's last non-blank line, so a blank separator before the next section stays
            insertAt = end
            while (insertAt > start + 1) and (lines[insertAt - 1].strip() == ""):
                insertAt -= 1
            lines.insert(insertAt, entry)
        else:
            lines[keyLine] = entry
    path.write_bytes(bom + (newline.join(lines) + newline).encode("utf-8"))


def _SectionStart(lines: list[str]) -> int | None:
    # the first section of that name, the one the profile API reads and writes
    for index, line in enumerate(lines):
        if line.strip().lower() == f"[{SECTION.lower()}]":
            return index
    return None


def _SectionEnd(lines: list[str], start: int) -> int:
    for index in range(start + 1, len(lines)):
        if lines[index].strip().startswith("["):
            return index
    return len(lines)


def _KeyLine(lines: list[str], start: int, end: int, key: str) -> int | None:
    pattern = re.compile(rf"^\s*{re.escape(key)}\s*=", re.IGNORECASE)
    for index in range(start + 1, end):
        if pattern.match(lines[index]):
            return index
    return None

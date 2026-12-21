"""Reading FSCTL_ENUM_USN_DATA output (desktop.windows.UsnRecords) from synthetic buffers: V2 and V3 records, the
next start, matching by name in any case with folders and other versions left out. And, on an elevated Windows
test run only, desktop.windows.NtfsIndex finding a temp exe through the real MFT."""

from __future__ import annotations

import ctypes
import os
import struct
import sys
import time
import uuid
from pathlib import Path

import pytest

from automaton_manager.desktop.windows import UsnRecords

EXE = "ZZZ-Automaton.exe"
DIRECTORY = 0x10
ARCHIVE = 0x20
# where the name starts in each record version (USN_RECORD_V2 / V3)
NAME_OFFSETS = {2: 60, 3: 76}
ID_BYTES = {2: 8, 3: 16}
# the pass reads the whole volume of tmp_path: a full system drive takes minutes, so CI puts the temp folder on its
# small work volume and a slow disk fails here instead of holding the job
MFT_PASS_LIMIT_SECONDS = 60


def _Record(name: str, fileId: int, attributes: int = ARCHIVE, major: int = 2) -> bytes:
    encoded = name.encode("utf-16-le")
    nameOffset = NAME_OFFSETS.get(major, 60)
    length = (nameOffset + len(encoded) + 7) // 8 * 8
    record = bytearray(length)
    struct.pack_into("<IHH", record, 0, length, major, 0)
    record[8:(8 + ID_BYTES.get(major, 8))] = fileId.to_bytes(ID_BYTES.get(major, 8), "little")
    struct.pack_into("<IHH", record, nameOffset - 8, attributes, len(encoded), nameOffset)
    record[nameOffset:(nameOffset + len(encoded))] = encoded
    return bytes(record)


def _Output(nextStart: int, *records: bytes) -> bytes:
    return struct.pack("<Q", nextStart) + b"".join(records)


def test_RecordsOfBothVersionsAreRead() -> None:
    output = _Output(0x1234, _Record("one.txt", 7), _Record("Two.exe", 9, DIRECTORY, major=3))
    assert UsnRecords.NextStart(output) == 0x1234
    records = list(UsnRecords.Records(output))
    assert [(record.name, record.isFolder) for record in records] == [("one.txt", False), ("Two.exe", True)]
    assert records[0].fileId == (7).to_bytes(8, "little")
    assert records[1].fileId == (9).to_bytes(16, "little")


def test_OnlyFilesWithTheNameInAnyCaseMatch() -> None:
    output = _Output(0, _Record("zzz-automaton.EXE", 1), _Record(EXE, 2, DIRECTORY), _Record("HSR-Automaton.exe", 3),
                     _Record(f"{EXE}.bak", 4), _Record(EXE, 5, major=3), _Record(EXE, 6, major=4))
    assert UsnRecords.MatchingFileIds(output, EXE) == [(1).to_bytes(8, "little"), (5).to_bytes(16, "little")]


def test_AnOutputWithoutTheNameIsNotParsed(monkeypatch) -> None:
    monkeypatch.setattr(UsnRecords, "Records", lambda _output: pytest.fail("parsed"))
    assert UsnRecords.MatchingFileIds(_Output(0, _Record("other.exe", 1)), EXE) == []


def test_AnEmptyOrTruncatedOutputEnds() -> None:
    assert list(UsnRecords.Records(_Output(0))) == []
    assert list(UsnRecords.Records(_Output(0) + bytes(8))) == []


def _Elevated() -> bool:
    return (sys.platform == "win32") and bool(ctypes.windll.shell32.IsUserAnAdmin())


@pytest.mark.skipif(not _Elevated(), reason="reading the MFT needs an elevated Windows process")
def test_TheRealIndexFindsATempExe(tmp_path: Path) -> None:
    from automaton_manager.desktop.windows import NtfsIndex

    exe = tmp_path / "deep" / f"Automaton-{uuid.uuid4().hex}.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"MZ")
    started = time.monotonic()
    found = NtfsIndex.Find(Path(tmp_path.anchor), exe.name.upper(),
                           lambda: (time.monotonic() - started) > MFT_PASS_LIMIT_SECONDS)
    elapsed = time.monotonic() - started
    assert elapsed <= MFT_PASS_LIMIT_SECONDS, f"MFT pass on {tmp_path.anchor} cut off after {elapsed:.0f} s"
    assert [os.path.normcase(path) for path in found] == [os.path.normcase(os.path.realpath(exe))]

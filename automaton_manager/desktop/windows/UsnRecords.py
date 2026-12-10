"""Reading the output of FSCTL_ENUM_USN_DATA (desktop.windows.NtfsIndex): 8 bytes with where the next call starts,
then one USN_RECORD_V2 or V3 per file. Pure bytes in, no Windows calls, so it is tested anywhere."""

from __future__ import annotations

import struct
from collections.abc import Iterator
from dataclasses import dataclass

FILE_ATTRIBUTE_DIRECTORY = 0x10
NEXT_START = struct.Struct("<Q")
# RecordLength, MajorVersion, MinorVersion
HEADER = struct.Struct("<IHH")
# where FileAttributes, FileNameLength and FileNameOffset sit, and how long the file id is, per major version
LAYOUTS = {2: (52, 8), 3: (68, 16)}
NAME_FIELDS = struct.Struct("<IHH")
FILE_ID_OFFSET = 8


@dataclass(frozen=True)
class UsnRecord:
    fileId: bytes
    attributes: int
    name: str

    @property
    def isFolder(self) -> bool:
        return bool(self.attributes & FILE_ATTRIBUTE_DIRECTORY)


def NextStart(output: bytes) -> int:
    """The StartFileReferenceNumber for the next FSCTL_ENUM_USN_DATA call."""
    return NEXT_START.unpack_from(output, 0)[0]


def Records(output: bytes) -> Iterator[UsnRecord]:
    """Every V2/V3 record in one call's output; any other version is stepped over."""
    offset = NEXT_START.size
    while (offset + HEADER.size) <= len(output):
        length, major, _minor = HEADER.unpack_from(output, offset)
        if length == 0:
            return
        if major in LAYOUTS:
            yield _Record(output, offset, major)
        offset += length


def _Record(output: bytes, offset: int, major: int) -> UsnRecord:
    fieldsAt, idLength = LAYOUTS[major]
    attributes, nameLength, nameOffset = NAME_FIELDS.unpack_from(output, offset + fieldsAt)
    fileId = output[(offset + FILE_ID_OFFSET):(offset + FILE_ID_OFFSET + idLength)]
    nameStart = offset + nameOffset
    name = output[nameStart:(nameStart + nameLength)].decode("utf-16-le", errors="replace")
    return UsnRecord(fileId, attributes, name)


def MatchingFileIds(output: bytes, fileName: str) -> list[bytes]:
    """The ids of the files (not folders) named `fileName`, any case. A whole volume is millions of records, so each
    output is first searched as bytes (lowercased: ASCII letters in UTF-16LE are the low byte of each pair) and only
    an output holding the name is parsed record by record."""
    target = fileName.casefold()
    if output.lower().find(target.encode("utf-16-le")) < 0:
        return []
    return [record.fileId for record in Records(output)
            if (record.name.casefold() == target) and (not record.isFolder)]

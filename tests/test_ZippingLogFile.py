"""The rotating log file: rotates past its size, zips what rolls off, keeps only the newest few, and a slow zip
holds up no logging call."""

from __future__ import annotations

import logging
import threading
import time
import zipfile
from pathlib import Path

import pytest

from automaton_manager.shared.ZippingLogFile import ZippingLogFile

NAME = "automaton_manager.log"
SLOW_SECONDS = 6.0


@pytest.fixture
def attach(tmp_path: Path):
    logger = logging.getLogger(f"zipping-test-{tmp_path.name}")
    logger.propagate = False
    logger.setLevel(logging.INFO)
    handlers = []

    def Attach(maxBytes: int, keep: int = 5) -> tuple[logging.Logger, ZippingLogFile]:
        handler = ZippingLogFile(tmp_path / NAME, maxBytes=maxBytes, keep=keep)
        logger.addHandler(handler)
        handlers.append(handler)
        return logger, handler

    yield Attach
    for handler in handlers:
        handler.close()
        logger.removeHandler(handler)


def _Zips(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.glob("*.zip"))


def _Read(archive: Path) -> str:
    with zipfile.ZipFile(archive) as opened:
        assert opened.namelist() == [NAME]
        return opened.read(NAME).decode("utf-8")


def test_ASmallLogNeverRotates(attach, tmp_path: Path) -> None:
    logger, handler = attach(maxBytes=200)
    logger.info("one line")
    handler.close()
    assert _Zips(tmp_path) == []
    assert (tmp_path / NAME).is_file()


def test_PassingTheSizeRotatesIntoAZipAndLeavesNoPlainCopy(attach, tmp_path: Path) -> None:
    logger, handler = attach(maxBytes=200)
    for index in range(20):
        logger.info("a needle %d in the haystack", index)
    handler.close()
    assert "a needle" in _Read(tmp_path / f"{NAME}.1.zip")
    assert sorted(path.name for path in tmp_path.iterdir() if path.suffix != ".zip") == [NAME]


def test_OnlyTheNewestAreKeptAndNumberOneIsTheNewest(attach, tmp_path: Path) -> None:
    logger, handler = attach(maxBytes=200, keep=3)
    for index in range(400):
        logger.info("line %d, rotating over and over", index)
    handler.close()
    assert _Zips(tmp_path) == [f"{NAME}.{index}.zip" for index in range(1, 4)]

    def FirstLine(text: str) -> int:
        return int(text.splitlines()[0].split("line ")[1].split(",")[0])

    assert FirstLine(_Read(tmp_path / f"{NAME}.1.zip")) > FirstLine(_Read(tmp_path / f"{NAME}.3.zip"))


def test_ASlowZipDoesNotHoldUpTheLogCallThatRotates(attach, tmp_path: Path, monkeypatch) -> None:
    logger, handler = attach(maxBytes=200)
    release = threading.Event()
    realZip = zipfile.ZipFile

    def SlowZip(*args, **kwargs):
        release.wait(SLOW_SECONDS)
        return realZip(*args, **kwargs)

    monkeypatch.setattr(zipfile, "ZipFile", SlowZip)
    logger.info("a first line, so the file is not empty")
    started = time.monotonic()
    logger.info("x" * 300)
    took = time.monotonic() - started
    release.set()
    handler.close()
    assert took < (SLOW_SECONDS / 2)
    assert _Zips(tmp_path) == [f"{NAME}.1.zip"]

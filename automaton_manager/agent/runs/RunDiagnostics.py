"""Only bytes written during this step belong to its diagnostic download."""

from __future__ import annotations

import base64
import logging
import threading
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from automaton_manager.agent.runs.StallWatchdog import LogPaths
from automaton_manager.shared import WireProtocol

CHUNK = 192 * 1024
log = logging.getLogger("automaton_manager.run")


def _Stamp(path: Path) -> tuple[int, int]:
    try:
        stat = path.stat()
        return stat.st_ino, stat.st_size
    except OSError:
        return 0, 0


class StepLog:
    def __init__(self, automaton) -> None:
        paths = LogPaths(automaton.dataDir, automaton.automatonId) if automaton else ()
        self.before = {path: _Stamp(path) for path in paths}

    def Read(self) -> bytes:
        for path, (inode, offset) in self.before.items():
            current, size = _Stamp(path)
            start = offset if ((inode == current) and (size >= offset)) else 0
            if size > start:
                try:
                    with path.open("rb") as stream:
                        stream.seek(start)
                        return stream.read(size - start)
                except OSError:
                    log.warning("Could not read the step log", exc_info=True)
        return b""


def Files(info: dict, reports: tuple[dict, ...], stepLog: StepLog, screenshot: bytes) -> dict[str, bytes]:
    prefix = f"step-{info['step']}"
    files = {}
    content = stepLog.Read()
    if content:
        files[f"{prefix}.log"] = content
    if screenshot:
        files[f"{prefix}-error-1.jpg"] = screenshot
    if info["failed"]:
        errors = [info["reason"]]
        for report in reports:
            if report["error"]:
                errors.append(report["error"]["text"])
            errors.extend(f"{item['name']} {item['detail']}" for item in report["items"] if item["status"] == "failed")
        files[f"{prefix}-errors.log"] = "\n\n".join(dict.fromkeys(filter(None, errors))).encode()
    return files


def ManagerLog(lines: list[dict]) -> bytes:
    return "".join(f"{datetime.fromtimestamp(line['t']).isoformat()} [{line['level']}] {line['msg']}\n"
                   for line in lines).encode()


def Messages(runId: str, name: str, content: bytes) -> Iterator[str]:
    for offset in range(0, len(content), CHUNK):
        data = base64.b64encode(content[offset:offset + CHUNK]).decode("ascii")
        yield WireProtocol.Encode(WireProtocol.RUN_ARTIFACT, {"runId": runId, "name": name, "offset": offset,
                                                            "data": data, "final": offset + CHUNK >= len(content)})


class Attachments:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.pending: dict[tuple[str, str], bytes] = {}

    def Add(self, runId: str, files: dict[str, bytes]) -> None:
        with self.lock:
            self.pending.update({(runId, name): data for name, data in files.items() if data})

    async def Send(self, socket, runId: str) -> None:
        with self.lock:
            pending = list(self.pending.items())
        for key, content in pending:
            if key[0] != runId:
                continue
            for message in Messages(*key, content):
                await socket.send(message)
            with self.lock:
                self.pending.pop(key, None)

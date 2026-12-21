"""The setup job's four steps as the wizard reads them: each pending, running, done or failed, with a code the desktop
turns into text and a technical detail for its log."""

from __future__ import annotations

ACCOUNT = "account"
ADDRESS = "address"
CERTIFICATE = "certificate"
SERVER = "server"
STEPS = (ACCOUNT, ADDRESS, CERTIFICATE, SERVER)

PENDING = "pending"
RUNNING = "running"
DONE = "done"
FAILED = "failed"


class SetupProgress:
    def __init__(self, steps: tuple[str, ...] = ()) -> None:
        self.running = bool(steps)
        # the full name once the account step knows it (myaddr: learned from the key)
        self.name = ""
        self._steps = [{"key": key, "state": PENDING, "code": "", "detail": ""} for key in steps]

    def _Step(self, key: str) -> dict:
        return next(step for step in self._steps if step["key"] == key)

    def Begin(self, key: str) -> None:
        self._Step(key)["state"] = RUNNING

    def Done(self, key: str, code: str = "") -> None:
        self._Step(key).update(state=DONE, code=code)

    def Fail(self, key: str, code: str, detail: str) -> None:
        self._Step(key).update(state=FAILED, code=code, detail=detail)
        self.running = False

    def Finish(self) -> None:
        self.running = False

    def Succeeded(self) -> bool:
        return bool(self._steps) and all(step["state"] == DONE for step in self._steps)

    def AsJson(self) -> dict:
        return {"running": self.running, "name": self.name, "steps": [dict(step) for step in self._steps]}

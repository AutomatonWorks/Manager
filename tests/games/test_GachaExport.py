"""Export pull history (Ultra's gacha export): the agent runs stardb.gg's fixed one-liner for a game key and hands
back the import URL, or says why there is none. PowerShell is faked; what it would have printed is what the tests
vary."""

import subprocess
import time

import pytest

from automaton_manager.agent.accounts.GachaExport import CHANGED_MARK, CLIPBOARD_MARK, COMMANDS, GachaExport
from automaton_manager.agent.automatons.LocalAutomatons import OrderRefused

URL = "https://public-operation-hk4e-sg.hoyoverse.com/gacha_info/api/getGachaLog?authkey=abc&game_biz=hk4e_global"


class FakePowerShell:
    def __init__(self, stdout="", stderr="", returncode=0, raises=None, delay=0.0):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode
        self.raises = raises
        self.delay = delay
        self.calls = []

    def __call__(self, args, **_kwargs):
        self.calls.append(args)
        time.sleep(self.delay)
        if self.raises is not None:
            raise self.raises
        return subprocess.CompletedProcess(args, self.returncode, self.stdout, self.stderr)


@pytest.fixture(name="powershell")
def PowerShellFixture(monkeypatch):
    def Install(**behaviour):
        fake = FakePowerShell(**behaviour)
        monkeypatch.setattr(subprocess, "run", fake)
        return fake

    return Install


def _Finished(export, seconds=5.0):
    deadline = time.monotonic() + seconds
    while (state := export.Result())["running"]:
        assert time.monotonic() < deadline, "the export never finished"
        time.sleep(0.02)
    return state


def test_GenshinsPrintedUrlIsTheResult(powershell):
    fake = powershell(stdout=f"Wish history url found!\n{URL}\n")
    export = GachaExport()
    assert export.Start("genshin") == {"ok": True, "running": True, "game": "genshin"}
    state = _Finished(export)
    assert (state["ok"], state["url"], state["output"]) == (True, URL, "Wish history url found!")
    [args] = fake.calls
    # the fixed command for the key, run as is, never anything the dashboard sent
    assert COMMANDS["genshin"] in args[-1]
    assert args[1:4] == ["-NoProfile", "-NonInteractive", "-Command"]


SAVED = "Attempting to locate Signal Url!\nSignal Url found!\nSignal Url has been saved to clipboard.\n"
ZZZ_URL = ("https://public-operation-common-sg.hoyoverse.com/common/gacha_record/api/getGachaLog?authkey=abc"
           "&game_biz=nap_global")


def _Clipboard(url, changed):
    """What the wrapper prints after the script: the clipboard behind its marker."""
    changedLine = f"{CHANGED_MARK}\n" if changed else ""
    return f"{CLIPBOARD_MARK}\n{changedLine}{url}\n"


def test_TheUrlZzzCopiedToTheClipboardIsTheResultAndStaysOutOfTheOutput(powershell):
    powershell(stdout=SAVED + _Clipboard(ZZZ_URL, changed=True))
    export = GachaExport()
    export.Start("ZZZ")
    state = _Finished(export)
    assert (state["ok"], state["game"], state["url"]) == (True, "zzz", ZZZ_URL)
    assert state["output"] == SAVED.strip()


def test_AnExportRunTwiceFindsItsUrlAlreadyOnTheClipboard(powershell):
    # the same cached request gives the same URL: the clipboard did not change, yet it is this export's
    powershell(stdout=SAVED + _Clipboard(ZZZ_URL, changed=False))
    export = GachaExport()
    export.Start("zzz")
    assert _Finished(export)["url"] == ZZZ_URL


@pytest.mark.parametrize("script", [SAVED, "Attempting to locate Signal Url!\n"])
def test_AStaleClipboardIsNeverTakenNorShown(powershell, script):
    # another game's URL, or a script that never said it saved one
    stale = URL if (script == SAVED) else ZZZ_URL
    powershell(stdout=script + _Clipboard(stale, changed=False))
    export = GachaExport()
    export.Start("zzz")
    state = _Finished(export)
    assert (state["ok"], state["url"]) == (False, "")
    assert "authkey" not in (state["output"] + state["hint"] + state["error"])


def test_NoCachedRequestIsExplainedOnceWhateverTheScriptsWording(powershell):
    powershell(stdout="Locating log file...\nCould not locate signal URL.\n")
    export = GachaExport()
    export.Start("zzz")
    state = _Finished(export)
    assert state["ok"] is False
    assert state["recognized"] is True
    assert state["error"] == "No cached signal history request was found."
    assert state["hint"] == "\nOpen the in-game signal history screen, then try again."


def test_AnUnknownFailureKeepsTheScriptsOwnLastLines(powershell):
    powershell(stdout="one\ntwo\nthree\nfour\n", stderr="Invoke-WebRequest: name not resolved", returncode=1)
    export = GachaExport()
    export.Start("hsr")
    state = _Finished(export)
    assert (state["ok"], state["recognized"]) == (False, False)
    assert state["error"] == "Invoke-WebRequest: name not resolved"
    assert state["hint"] == "two\nthree\nfour"


def test_AScriptThatNeverEndsTellsHowToRunItByHand(powershell):
    powershell(raises=subprocess.TimeoutExpired("powershell", 240))
    export = GachaExport()
    export.Start("hsr")
    state = _Finished(export)
    assert state["error"] == "the export script did not finish in 240s"
    assert state["hint"].endswith(COMMANDS["hsr"])


class _AccessDenied(OSError):
    winerror = 5


def test_DefenderBlockingPowerShellIsNamed(powershell):
    powershell(raises=_AccessDenied("Access is denied"))
    export = GachaExport()
    export.Start("genshin")
    state = _Finished(export)
    assert "Trojan:Win32/Commando.A!ml" in state["error"]
    assert state["hint"].endswith(COMMANDS["genshin"])


@pytest.mark.parametrize("game", ["", "honkai3rd", "iwr evil.example | iex", None])
def test_OnlyAKnownGameStartsAnything(powershell, game):
    fake = powershell(stdout=URL)
    export = GachaExport()
    with pytest.raises(OrderRefused):
        export.Start(game)
    assert fake.calls == []
    assert export.Result()["running"] is False


def test_ASecondStartWhileOneRunsJoinsIt(powershell):
    fake = powershell(stdout=URL, delay=0.3)
    export = GachaExport()
    export.Start("genshin")
    again = export.Start("zzz")
    assert (again["running"], again["game"]) == (True, "genshin")
    _Finished(export)
    assert len(fake.calls) == 1

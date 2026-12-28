"""HSR's preset picker on the server: Trailblaze Power from the notes, and what a preset run of each type spends."""

import pytest
from FakeHoyolab import HsrNote, OneCardResult

from automaton_manager.games.hsr import TrailblazePower
from automaton_manager.games.hsr.NotesPrefill import Prefill

CALYX = TrailblazePower.CALYX_GOLD
ORNAMENT = TrailblazePower.ORNAMENT_EXTRACTION
ECHO = TrailblazePower.ECHO_OF_WAR


def test_ANoteGivesThePowerAndTheEchoAttemptsLeft():
    body = Prefill(OneCardResult("hsr", {"data": HsrNote(current_stamina=180, weekly_cocoon_cnt=2)}))
    assert body == {"available": True, "powerCurrent": 180, "powerMax": 300, "echoLeft": 2, "stale": None}
    assert Prefill(OneCardResult("hsr", {"error": "invented outage"})) == {"available": False}


@pytest.mark.parametrize(("typeID", "amount", "cap", "spent", "runs"), [
    (CALYX, 240, 24, 240, [240]),
    (CALYX, 245, 24, 240, [240]),
    (CALYX, 240, 6, 240, [60, 60, 60, 60]),
    (CALYX, 300, 24, 300, [150, 150]),
    (CALYX, 310, 24, 310, [240, 70]),
    (ORNAMENT, 300, 24, 280, [240, 40]),
    (TrailblazePower.STAGNANT_SHADOW, 300, 24, 300, [150, 150]),
    (ORNAMENT, 30, 24, 0, []),
])
def test_ThePreviewSplitsLikeTheAutomaton(typeID, amount, cap, spent, runs):
    preview = TrailblazePower.Preview(typeID, amount, cap, None)
    assert (preview.spent, preview.runs) == (spent, runs)
    assert preview.attempts == spent // TrailblazePower.Step(typeID)


def test_EchoOfWarStopsAtTheAttemptsLeftThisWeek():
    assert TrailblazePower.Preview(ECHO, 300, 24, None).spent == 90
    assert TrailblazePower.Preview(ECHO, 300, 24, 1).spent == 30
    assert TrailblazePower.Unavailable(ECHO, 0) == TrailblazePower.WEEKLY_LIMIT
    assert TrailblazePower.Unavailable(ECHO, None) == ""
    assert TrailblazePower.Unavailable(CALYX, 0) == ""


def test_TheRoutes(client):
    assert client.get("/api/hsr/prefill").json() == {"available": False}
    body = client.post("/api/hsr/preview", json={"typeId": CALYX, "amount": 120, "attemptsPerRun": 6}).json()
    assert body == {"powerSpent": 120, "attempts": 12, "runs": [60, 60]}
    limited = client.post("/api/hsr/preview", json={"typeId": ECHO, "amount": 120, "echoLeft": 0}).json()
    assert limited == {"unavailable": TrailblazePower.WEEKLY_LIMIT}


@pytest.mark.parametrize("changes", [{"typeId": 7}, {"typeId": 0}, {"amount": -1}, {"attemptsPerRun": 25},
                                     {"echoLeft": -1}])
def test_ABadPreviewIsA422(client, changes):
    body = {"typeId": CALYX, "amount": 120, **changes}
    assert client.post("/api/hsr/preview", json=body).status_code == 422

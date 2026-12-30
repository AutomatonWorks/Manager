"""HSR's preset picker on the server: Trailblaze Power from the notes, and what a preset run of each type spends."""

import pytest
from FakeHoyolab import CardOf, HsrNote

from automaton_manager.games.hsr import TrailblazePower
from automaton_manager.games.hsr.NotesPrefill import Prefill
from automaton_manager.hoyolab.NoteCards import NoteOfAccount

CALYX = TrailblazePower.CALYX_GOLD
ORNAMENT = TrailblazePower.ORNAMENT_EXTRACTION
ECHO = TrailblazePower.ECHO_OF_WAR


def test_ANoteGivesThePowerAndTheEchoAttemptsLeft():
    body = Prefill({"data": HsrNote(current_stamina=180, weekly_cocoon_cnt=2)})
    assert body == {"available": True, "powerCurrent": 180, "powerMax": 300, "echoLeft": 2, "stale": None}
    assert Prefill({"error": "invented outage"}) == {"available": False}
    assert Prefill(None) == {"available": False}


def test_TheUidPicksTheAccountsNoteAndNeverAnotherOnes():
    main, alt = {"data": HsrNote(current_stamina=180)}, {"data": HsrNote(current_stamina=20)}
    mainKey, altKey = CardOf("hsr"), "hsr:700000009"
    pairs = {mainKey: {"game": "hsr"}, altKey: {"game": "hsr"}}
    polled = {"pairs": pairs, "notes": {mainKey: main, altKey: alt}}
    shown = {"pairs": {mainKey: pairs[mainKey]}, "notes": {mainKey: main}}
    assert NoteOfAccount(polled, shown, "hsr", "700000009") is alt
    assert NoteOfAccount(polled, shown, "hsr", "700000008") is None
    assert NoteOfAccount(polled, shown, "zzz", "700000009") is None
    assert NoteOfAccount(polled, shown, "hsr", "") is main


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


@pytest.mark.parametrize(("amount", "echoLeft", "echoSpent", "spent"), [
    (240, 3, 90, 150), (240, 1, 30, 210), (240, 0, 0, 240), (50, 3, 30, 20), (20, 3, 0, 20),
])
def test_TheWeeklyEchoTakesItsPowerBeforeThePresetStage(client, amount, echoLeft, echoSpent, spent):
    body = {"typeId": CALYX, "amount": amount, "echoLeft": echoLeft, "weeklyEcho": True}
    reply = client.post("/api/hsr/preview", json=body).json()
    assert (reply["echoSpent"], reply["echoAttempts"], reply["powerSpent"]) == (echoSpent, echoSpent // 30, spent)


@pytest.mark.parametrize(("changes", "spent", "attempts", "runs", "paid"), [
    ({"amount": 320, "immersifiers": 3}, 200, 8, [40, 160], 3),
    ({"amount": 178, "immersifiers": 3}, 40, 4, [40], 3),
    ({"amount": 80, "immersifiers": 12}, 0, 2, [0], 2),
    ({"amount": 320, "immersifiers": 0}, 320, 8, [160, 160], 0),
    # the weekly boss takes power only, never what the Immersifiers are worth
    ({"amount": 160, "immersifiers": 3, "weeklyEcho": True}, 0, 3, [0], 3),
    ({"amount": 320, "typeId": CALYX, "immersifiers": 3}, 320, 32, [160, 160], 0),
])
def test_ImmersifiersPayWholeAttemptsBeforeAnyPower(client, changes, spent, attempts, runs, paid):
    reply = client.post("/api/hsr/preview", json={"typeId": ORNAMENT, **changes}).json()
    assert (reply["powerSpent"], reply["attempts"], reply["runs"], reply["immersifiers"]) == (spent, attempts, runs, paid)


def test_TheRoutes(client):
    assert client.post("/api/hsr/prefill", json={}).json() == {"available": False}
    assert client.post("/api/hsr/prefill", json={"uid": "x"}).status_code == 422
    body = client.post("/api/hsr/preview", json={"typeId": CALYX, "amount": 120, "attemptsPerRun": 6}).json()
    assert body == {"powerSpent": 120, "attempts": 12, "runs": [60, 60], "echoSpent": 0, "echoAttempts": 0,
                    "immersifiers": 0}
    limited = client.post("/api/hsr/preview", json={"typeId": ECHO, "amount": 120, "echoLeft": 0}).json()
    assert limited == {"unavailable": TrailblazePower.WEEKLY_LIMIT}


def test_AStageImageComesFromTheBundledCopy(client):
    reply = client.get("/api/hsr/stage-image/Echo-001")
    assert (reply.status_code, reply.headers["content-type"]) == (200, "image/png")
    assert reply.content.startswith(b"\x89PNG")


@pytest.mark.parametrize("changes", [{"typeId": 7}, {"typeId": 0}, {"amount": -1}, {"attemptsPerRun": 25},
                                     {"echoLeft": -1}, {"immersifiers": -1}])
def test_ABadPreviewIsA422(client, changes):
    body = {"typeId": CALYX, "amount": 120, **changes}
    assert client.post("/api/hsr/preview", json=body).status_code == 422

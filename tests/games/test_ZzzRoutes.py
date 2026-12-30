"""The stage modal's routes, against a registry holding one client with an invented ZZZ-style automaton."""

import pytest
from conftest import FAKE_CLIENT_ID

CATALOG = {"types": [
    {"id": 1, "name": "Area Patrol", "stages": [{"id": 1, "name": "Zone A"}]},
    {"id": 2, "name": "Basic Material", "stages": [{"id": 1, "name": "Alpha"}, {"id": 2, "name": "Beta"}]},
    {"id": 6, "name": "Notorious Hunt", "stages": [{"id": 1, "name": "Hunt X"}]},
    {"id": 7, "name": "Expert Challenge",
     "stages": [{"id": 1, "name": "[Burnout] Trial"}, {"id": 2, "name": "Plain Trial", "image": "ExpCh-001"}]},
]}


def _Manifest(stages):
    settings = {"version": 1, "groups": []}
    if stages is not None:
        settings["stages"] = stages
    return {"app": "Test-Automaton", "remoteSettings": settings}


@pytest.fixture
def seeded(client):
    registry = client.app.state.context.registry
    registry.Connect(FAKE_CLIENT_ID, "TEST-PC-01", "0.0.0")
    registry.SetAutomatons(FAKE_CLIENT_ID, [
        {"id": "Test-Automaton", "status": {"state": "closed"}, "manifest": _Manifest(CATALOG)},
        {"id": "Bare-Automaton", "status": {"state": "closed"}, "manifest": _Manifest(None)},
        {"id": "Odd-Automaton", "status": {"state": "closed"}, "manifest": _Manifest({"types": "nope"})},
    ])
    return client


def _Url(action):
    return f"/api/clients/{FAKE_CLIENT_ID}/zzz/{action}"


def _Pick(**changes):
    body = {"automaton": "Test-Automaton", "flow": "combat", "typeId": 2, "stageId": 1, "amount": 160}
    return {**body, **changes}


def test_TheStageListCarriesTheRulesOfEachType(seeded):
    body = seeded.get(_Url("stages"), params={"automaton": "Test-Automaton"}).json()
    types = {entry["id"]: entry for entry in body["types"]}
    assert [entry["name"] for entry in body["types"]] == ["Area Patrol", "Basic Material", "Notorious Hunt",
                                                          "Expert Challenge"]
    assert (types[6]["unit"], types[6]["coffee"], types[6]["presetAllowed"]) == ("runs", "hidden", False)
    assert (types[1]["unit"], types[1]["coffee"], types[1]["presetAllowed"]) == ("battery", "off", True)
    assert (types[2]["coffee"], types[2]["cardsAdjustable"]) == ("choose", True)
    assert types[7]["stages"] == [{"id": 1, "name": "Trial", "burnout": True, "image": ""},
                                  {"id": 2, "name": "Plain Trial", "burnout": False, "image": "ExpCh-001"}]


def test_AStageImageComesFromTheBundledCopy(seeded):
    reply = seeded.get("/api/zzz/stage-image/ExpCh-001")

    assert reply.status_code == 200
    assert reply.headers["content-type"] == "image/png"
    assert reply.content.startswith(b"\x89PNG")


@pytest.mark.parametrize("key", ["ExpCh-999", "..%2FStageCatalog", "Exp.Ch"])
def test_AnUnknownOrPathLikeImageIs404(seeded, key):
    assert seeded.get(f"/api/zzz/stage-image/{key}").status_code == 404
    assert seeded.get(f"/api/hsr/stage-image/{key}").status_code == 404


@pytest.mark.parametrize(("automaton", "status"), [("Nobody", 404), ("Bare-Automaton", 404), ("Odd-Automaton", 422)])
def test_ASourceWithoutAUsableCatalogIsRefused(seeded, automaton, status):
    assert seeded.get(_Url("stages"), params={"automaton": automaton}).status_code == status


def test_AnUnknownClientIs404(client):
    assert client.get("/api/clients/nobody/zzz/stages", params={"automaton": "Test-Automaton"}).status_code == 404


def test_ACombatPreviewSplitsWhatTheBatteryPaysFor(seeded):
    body = seeded.post(_Url("preview"), json=_Pick()).json()
    assert body == {"batterySpent": 160, "runs": [80, 80]}


def test_BelowOneStepTheCombatPreviewSpendsNothing(seeded):
    body = seeded.post(_Url("preview"), json=_Pick(amount=10)).json()
    assert (body["batterySpent"], body["runs"]) == (0, [])


def test_TheInteractivePreviewAddsTheCoffeeUnlessDailiesAreDone(seeded):
    withCoffee = seeded.post(_Url("preview"), json=_Pick(flow="interactive", amount=100)).json()
    assert (withCoffee["batterySpent"], sum(withCoffee["runs"])) == (180, 180)
    done = seeded.post(_Url("preview"), json=_Pick(flow="interactive", amount=100, dailiesDone=True)).json()
    assert (done["batterySpent"], sum(done["runs"])) == (100, 100)


def test_ThePresetPreviewCountsTheCoffeeItsDailiesClaimFirst(seeded):
    withCoffee = seeded.post(_Url("preview"), json=_Pick(flow="preset", amount=100)).json()
    assert (withCoffee["batterySpent"], sum(withCoffee["runs"])) == (180, 180)
    espresso = seeded.post(_Url("preview"), json=_Pick(flow="preset", amount=100, espresso=True)).json()
    assert espresso["batterySpent"] == 160
    done = seeded.post(_Url("preview"), json=_Pick(flow="preset", amount=100, dailiesDone=True)).json()
    assert done["batterySpent"] == 100


def test_APresetWithAnEmptyBatteryAndTheDailiesDoneRunsNothing(seeded):
    body = seeded.post(_Url("preview"), json=_Pick(flow="preset", amount=0, dailiesDone=True)).json()
    assert (body["batterySpent"], body["runs"]) == (0, [])


def test_OptimizeWorksForThePresetFlow(seeded):
    body = seeded.post(_Url("optimize"), json=_Pick(flow="preset", amount=100)).json()
    assert body["applies"] is True
    chosen = seeded.post(_Url("preview"), json=_Pick(flow="preset", amount=100, espresso=body["espresso"],
                                                     cards=body["cards"])).json()
    assert chosen["runs"] == body["runs"]


def test_ThePrefillIsEmptyWithoutNotes(client):
    assert client.post("/api/zzz/prefill", json={}).json() == {"available": False}


def test_NotoriousHuntCountsRunsAndClampsThem(seeded):
    assert seeded.post(_Url("preview"), json=_Pick(typeId=6, amount=3)).json() == {"notoriousRuns": 3}
    assert seeded.post(_Url("preview"), json=_Pick(typeId=6, amount=99)).json() == {"notoriousRuns": 9}


def test_ABurnoutStageTakesTwoChargesPerRun(seeded):
    burnout = seeded.post(_Url("preview"), json=_Pick(typeId=7, stageId=1, amount=80)).json()
    plain = seeded.post(_Url("preview"), json=_Pick(typeId=7, stageId=2, amount=80)).json()
    assert burnout["runs"] == [80]
    assert plain["runs"] == [40, 40]


@pytest.mark.parametrize("changes", [
    {"stageId": 99}, {"typeId": 99}, {"flow": "farm"}, {"amount": -1}, {"amount": 10000}, {"cards": 6},
    {"cards": 0}, {"automaton": "Odd-Automaton"},
])
def test_ABadPreviewRequestIsA422(seeded, changes):
    assert seeded.post(_Url("preview"), json=_Pick(**changes)).status_code == 422


def test_OptimizeFindsTheCoffeeAndCardsThatNeedTheFewestRuns(seeded):
    body = seeded.post(_Url("optimize"), json=_Pick(flow="interactive", amount=120)).json()
    assert body["applies"] is True
    assert body["cardsApply"] is True
    assert body["cards"] in range(1, 6)
    assert body["batterySpent"] == sum(body["runs"])
    chosen = seeded.post(_Url("preview"), json=_Pick(flow="interactive", amount=120, espresso=body["espresso"],
                                                     cards=body["cards"])).json()
    assert chosen["runs"] == body["runs"]


def test_OptimizeHasNothingToDoForNotoriousHunt(seeded):
    assert seeded.post(_Url("optimize"), json=_Pick(typeId=6, amount=3)).json() == {"applies": False}


def test_OptimizeLeavesTheCardsAloneWhereTheTypeFixesThem(seeded):
    body = seeded.post(_Url("optimize"), json=_Pick(typeId=1, amount=120, cards=3)).json()
    assert (body["cardsApply"], body["cards"]) == (False, 3)

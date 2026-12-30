"""Settings > Alert thresholds: defaults, overrides saved to server.json, and the calendar coloured by them."""

import pytest

from automaton_manager.alerts import Thresholds


@pytest.mark.parametrize("game", ["genshin", "zzz", "hsr"])
def test_EventsShowTwoDaysBeforeTheirStartUnlessOverridden(game):
    assert Thresholds.Effective({})[game]["events"]["lead_h"] == 48
    assert Thresholds.Effective({game: {"events": {"lead_h": 36}}})[game]["events"]["lead_h"] == 36


def test_OnlyChangedFieldsAreStored():
    submitted = Thresholds.Effective({})
    submitted["zzz"]["events"]["urgent_pct"] = 20
    submitted["hsr"]["banner"]["red_h"] = 12.25
    assert Thresholds.Overrides(submitted) == {"zzz": {"events": {"urgent_pct": 20.0}},
                                               "hsr": {"banner": {"red_h": 12.2}}}


@pytest.mark.parametrize("submitted", [[], {"wuwa": {}}, {"zzz": {"moon": {}}}, {"zzz": {"events": {"red_h": 5}}},
                                       {"zzz": {"battery": {"green": False}}}, {"zzz": {"events": {"lead_h": 0}}},
                                       {"zzz": {"events": {"warn_pct": True}}},
                                       {"genshin": {"weekly_boss": {"target": 4}}},
                                       {"genshin": {"weekly_boss": {"target": 1.5}}},
                                       {"zzz": {"battery": {"target": 2}}}])
def test_BadTablesAreRefused(submitted):
    with pytest.raises(Thresholds.BadThresholds):
        Thresholds.Overrides(submitted)


def test_TheWeeklyBossTargetIsStoredAsAWholeNumber():
    submitted = Thresholds.Effective({})
    submitted["genshin"]["weekly_boss"]["target"] = 2
    assert Thresholds.Overrides(submitted) == {"genshin": {"weekly_boss": {"target": 2}}}


def test_TheRouteSavesOverridesAndTheCalendarUsesThem(client, serverConfig):
    table = client.get("/api/thresholds").json()
    assert table["games"] == ["genshin", "zzz", "hsr"]
    assert table["fields"]["zzz"][0] == {"line": "events", "label": "Events & Reminders"}
    table["thresholds"]["zzz"]["events"]["lead_h"] = 72
    saved = client.put("/api/thresholds", json={"thresholds": table["thresholds"]})
    assert saved.json()["thresholds"]["zzz"]["events"]["lead_h"] == 72
    assert serverConfig.thresholds == {"zzz": {"events": {"lead_h": 72.0}}}
    games = {game["key"]: game for game in client.get("/api/calendar").json()["games"]}
    assert games["zzz"]["eventThresholds"]["leadH"] == 72
    assert client.put("/api/thresholds", json={"thresholds": {"zzz": {"events": {"lead_h": 9000}}}}).status_code == 422

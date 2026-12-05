"""The games block of server.json: defaults for an older file, a bad block reported instead of replaced."""

import json

import pytest

from automaton_manager.eventcalendar import Games
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.shared.JsonConfig import ConfigUnreadable


def _Write(dataDir, content):
    dataDir.mkdir()
    path = dataDir / "server.json"
    path.write_text(json.dumps(content) if isinstance(content, dict) else content)
    return path


def test_AFileWithoutGamesGetsTheDefaults(dataDir):
    _Write(dataDir, {"port": 9000, "agentToken": "kept"})
    config = ServerConfig.Load(dataDir)
    assert config.games == Games.DefaultGameSettings()
    assert Games.OrderedGames(config.games) == ["genshin", "zzz", "hsr"]


def test_SavedSettingsAreKeptAndMissingFieldsFilled(dataDir):
    _Write(dataDir, {"agentToken": "kept", "games": {"hsr": {"region": "asia", "order": -1}}})
    config = ServerConfig.Load(dataDir)
    assert config.games["hsr"] == {"label": "Honkai: Star Rail", "order": -1, "region": "asia", "enabled": True}
    assert Games.OrderedGames(config.games)[0] == "hsr"
    assert Games.EnneadShiftSeconds(config.games, "hsr") == 0
    assert Games.EnneadShiftSeconds(config.games, "zzz") == 7 * 3600


def test_OldPerGameSourceSwitchesAreDroppedAndAllSourcesStartOn(dataDir):
    _Write(dataDir, {"agentToken": "kept", "games": {"zzz": {"region": "asia", "sources": {"ennead": False}},
                                                    "hsr": {"sources": {"automatonworks": False}}}})
    config = ServerConfig.Load(dataDir)
    assert "sources" not in config.games["zzz"]
    assert config.games["zzz"]["region"] == "asia"
    assert config.calendarSources == {"ennead": True, "automatonworks": True}
    config.Save(dataDir)
    saved = json.loads((dataDir / "server.json").read_text())
    assert all("sources" not in entry for entry in saved["games"].values())
    assert saved["calendarSources"] == {"ennead": True, "automatonworks": True}


def test_TheSourceSwitchesAreKeptAndAMissingOneStartsOn(dataDir):
    _Write(dataDir, {"agentToken": "kept", "calendarSources": {"ennead": False}})
    assert ServerConfig.Load(dataDir).calendarSources == {"ennead": False, "automatonworks": True}


def test_OnlyEnabledGamesShowAndAllStartEnabled():
    settings = Games.DefaultGameSettings()
    assert Games.VisibleGames(settings) == ["genshin", "zzz", "hsr"]
    settings["zzz"]["enabled"] = False
    assert Games.VisibleGames(settings) == ["genshin", "hsr"]
    for game in settings.values():
        game["enabled"] = False
    assert Games.VisibleGames(settings) == []


@pytest.mark.parametrize("games", [[], {"wuwa": {}}, {"zzz": "europe"}, {"zzz": {"region": "moon"}},
                                   {"zzz": {"order": "first"}}, {"zzz": {"label": 3}}, {"zzz": {"enabled": "yes"}}])
def test_ABadGamesBlockIsReportedAndNeverOverwritten(dataDir, games):
    path = _Write(dataDir, {"agentToken": "", "games": games})
    before = path.read_text()
    with pytest.raises(ConfigUnreadable):
        ServerConfig.Load(dataDir)
    assert path.read_text() == before


@pytest.mark.parametrize("sources", [[], {"rss": True}, {"ennead": 1}])
def test_BadSourceSwitchesAreReportedAndNeverOverwritten(dataDir, sources):
    path = _Write(dataDir, {"agentToken": "", "calendarSources": sources})
    before = path.read_text()
    with pytest.raises(ConfigUnreadable):
        ServerConfig.Load(dataDir)
    assert path.read_text() == before

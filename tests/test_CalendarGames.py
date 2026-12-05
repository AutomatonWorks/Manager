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
    _Write(dataDir, {"agentToken": "kept", "games": {"hsr": {"region": "asia", "order": -1},
                                                    "zzz": {"sources": {"ennead": False}}}})
    config = ServerConfig.Load(dataDir)
    assert config.games["hsr"] == {"label": "Honkai: Star Rail", "order": -1, "region": "asia", "enabled": True,
                                   "sources": {"ennead": True, "automatonworks": True}}
    assert config.games["zzz"]["sources"] == {"ennead": False, "automatonworks": True}
    assert Games.OrderedGames(config.games)[0] == "hsr"
    assert Games.EnneadShiftSeconds(config.games, "hsr") == 0
    assert Games.EnneadShiftSeconds(config.games, "zzz") == 7 * 3600


def test_OnlyEnabledGamesShowAndAllStartEnabled():
    settings = Games.DefaultGameSettings()
    assert Games.VisibleGames(settings) == ["genshin", "zzz", "hsr"]
    settings["zzz"]["enabled"] = False
    assert Games.VisibleGames(settings) == ["genshin", "hsr"]
    for game in settings.values():
        game["enabled"] = False
    assert Games.VisibleGames(settings) == []


@pytest.mark.parametrize("games", [[], {"wuwa": {}}, {"zzz": "europe"}, {"zzz": {"region": "moon"}},
                                   {"zzz": {"order": "first"}}, {"zzz": {"label": 3}}, {"zzz": {"enabled": "yes"}},
                                   {"zzz": {"sources": {"rss": True}}}, {"zzz": {"sources": {"ennead": 1}}},
                                   {"zzz": {"sources": []}}])
def test_ABadGamesBlockIsReportedAndNeverOverwritten(dataDir, games):
    path = _Write(dataDir, {"agentToken": "", "games": games})
    before = path.read_text()
    with pytest.raises(ConfigUnreadable):
        ServerConfig.Load(dataDir)
    assert path.read_text() == before

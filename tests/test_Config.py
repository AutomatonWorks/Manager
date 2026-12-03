import json

import pytest

from automaton_manager.agent.AgentConfig import AgentConfig
from automaton_manager.server.ServerConfig import DEFAULT_PORT, ServerConfig
from automaton_manager.shared.DataDir import DATA_DIR_VARIABLE, DefaultDataDir
from automaton_manager.shared.JsonConfig import ConfigUnreadable


def test_FirstStartGeneratesAndKeepsTheToken(dataDir):
    first = ServerConfig.Load(dataDir)
    assert first.agentToken != ""
    assert first.port == DEFAULT_PORT
    assert ServerConfig.Load(dataDir).agentToken == first.agentToken


def test_ExistingValuesAreKeptAndUnknownKeysIgnored(dataDir):
    dataDir.mkdir()
    (dataDir / "server.json").write_text(json.dumps({"port": 9000, "agentToken": "kept", "retired": 1}))
    config = ServerConfig.Load(dataDir)
    assert (config.port, config.agentToken) == (9000, "kept")


@pytest.mark.parametrize("content", ["{ broken", "[]"])
def test_UnreadableFileIsNeverOverwritten(dataDir, content):
    dataDir.mkdir()
    path = dataDir / "server.json"
    path.write_text(content)
    with pytest.raises(ConfigUnreadable):
        ServerConfig.Load(dataDir)
    assert path.read_text() == content


def test_AgentIdIsStableAndNameIsNotPersisted(dataDir):
    first = AgentConfig.Load(dataDir)
    assert first.clientId != ""
    assert first.name != ""
    assert AgentConfig.Load(dataDir).clientId == first.clientId
    assert json.loads((dataDir / "agent.json").read_text())["name"] == ""


def test_TheDataDirVariableWins(monkeypatch, tmp_path):
    # the Docker image sets it, so a bare `automaton-manager reset-password` in the container finds /data
    monkeypatch.setenv(DATA_DIR_VARIABLE, str(tmp_path))
    assert DefaultDataDir() == tmp_path
    monkeypatch.delenv(DATA_DIR_VARIABLE)
    assert DefaultDataDir() != tmp_path

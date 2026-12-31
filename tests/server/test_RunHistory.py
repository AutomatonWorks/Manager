import base64
import io
import time
import zipfile

from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN, WaitFor

from automaton_manager.server.clients.ClientRegistry import ClientRegistry
from automaton_manager.shared import WireProtocol

ROOT = f"/api/clients/{FAKE_CLIENT_ID}"
HISTORY = f"{ROOT}/run_history"
RUN = f"{HISTORY}/abc"
OTHER = "/api/clients/other/run_history/abc"


def _Report(runId="abc", endedAt=None):
    end = time.time() if endedAt is None else endedAt
    step = {"step": 1, "automaton": "Fake", "failed": True, "reason": "Timeout",
            "request": {"mode": "dailies", "account": "2"}}
    return {"runId": runId, "total": 1, "startedAt": end - 10, "endedAt": end, "source": "Manual",
            "entries": [{"step": 1, "error": {"summary": "Timeout", "text": "trace"}}], "steps": [step]}


def _Chunk(data, offset=0, final=True, name="step-1.log"):
    return {"runId": "abc", "name": name, "offset": offset, "final": final,
            "data": base64.b64encode(data).decode("ascii")}


def test_HistoryAndDownloadsRequireLogin(client):
    client.cookies.clear()
    for path in (HISTORY, RUN, RUN + "/download", RUN + "/download?name=manager.log"):
        assert client.get(path).status_code == 401
    assert client.put(RUN + "/pin", json={"pinned": True}).status_code == 401


def test_OfflinePcKeepsItsDiagnosticsAfterSocketUpload(client):
    hello = {"protocol": WireProtocol.PROTOCOL_VERSION, "clientId": FAKE_CLIENT_ID, "name": FAKE_CLIENT_NAME,
             "version": "1.0", "features": [WireProtocol.FEATURE_RUN_REPORT]}
    with client.websocket_connect("/ws/agent", headers={"Authorization": f"Bearer {FAKE_TOKEN}"}) as socket:
        socket.send_text(WireProtocol.Encode(WireProtocol.HELLO, hello))
        assert WireProtocol.Decode(socket.receive_text()).verb == WireProtocol.WELCOME
        report = _Report()
        socket.send_text(WireProtocol.Encode(WireProtocol.RUN_REPORT, {**report, "endedAt": None}))
        for name in ("manager.log", "step-1-errors.log", "step-1-error-1.jpg"):
            socket.send_text(WireProtocol.Encode(WireProtocol.RUN_ARTIFACT, _Chunk(name.encode(), name=name)))
        socket.send_text(WireProtocol.Encode(WireProtocol.RUN_REPORT, report))
        WaitFor(lambda: client.get(HISTORY).json()["runs"])
    assert len(client.get(RUN).json()["files"]) == 3
    image = client.get(RUN + "/download?name=step-1-error-1.jpg")
    assert image.headers["content-type"] == "image/jpeg"
    assert image.content == b"step-1-error-1.jpg"


def test_HistorySeparatesPcsAndRejectsUnsafeArchiveNames(client):
    registry = client.app.state.context.registry
    registry.SetRunReport(FAKE_CLIENT_ID, _Report())
    for name in ("../step-1.log", "C:\\step-1.log", "report.json", "step-1.html", "manager.log\r\n"):
        registry.history.AddChunk(FAKE_CLIENT_ID, _Chunk(b"bad", name=name))
    registry.history.AddChunk("other", _Chunk(b"other"))
    assert client.get(RUN).json()["files"] == []
    assert client.get(OTHER).status_code == 404
    assert client.get(OTHER + "/download").status_code == 404
    assert client.put(OTHER + "/pin", json={"pinned": True}).status_code == 404
    assert client.get(RUN + "/download", params={"name": "../report.json"}).status_code == 404


def test_OnlyCompleteFilesCanBeDownloadedAndTheZipContainsTheReport(client):
    registry = client.app.state.context.registry
    report = _Report()
    registry.SetRunReport(FAKE_CLIENT_ID, {**report, "endedAt": None})
    registry.history.AddChunk(FAKE_CLIENT_ID, _Chunk(b"first", final=False))
    registry.history.AddChunk(FAKE_CLIENT_ID, _Chunk(b"oops", offset=9))
    assert client.get(HISTORY).json()["runs"] == []
    registry.SetRunReport(FAKE_CLIENT_ID, report)
    assert client.get(RUN + "/download?name=step-1.log").status_code == 404
    registry.history.AddChunk(FAKE_CLIENT_ID, _Chunk(b"second", offset=5))
    assert client.get(RUN).json()["files"] == [{"name": "step-1.log", "size": 11}]
    response = client.get(RUN + "/download?name=step-1.log")
    assert response.content == b"firstsecond"
    assert "attachment" in response.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(client.get(RUN + "/download").content)) as archive:
        assert archive.read("step-1.log") == b"firstsecond"
        assert b"Timeout" in archive.read("report.json")


def test_RestartReplayAndForgetKeepHistoryConsistent(client, dataDir):
    registry = client.app.state.context.registry
    registry.Disconnect(registry.Connect(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "1"))
    report = _Report()
    registry.SetRunReport(FAKE_CLIENT_ID, report)
    registry.SetRunReport(FAKE_CLIENT_ID, _Report("older", time.time() - 300))
    assert client.put(RUN + "/pin", json={"pinned": True}).json() == {"pinned": True}
    registry.SetRunReport(FAKE_CLIENT_ID, report)
    fresh = ClientRegistry(dataDir)
    assert fresh.RunReport(FAKE_CLIENT_ID)["report"] == report
    runs = client.get(HISTORY).json()["runs"]
    assert [run["runId"] for run in runs] == ["abc", "older"]
    assert runs[0]["pinned"] and runs[0]["steps"][0]["failed"]
    assert "request" not in runs[0]["steps"][0]
    assert client.get(RUN).json()["report"] == report
    assert client.delete(ROOT).status_code == 200
    assert client.get(HISTORY).json()["runs"] == []


def test_SevenDaysFromCompletionUnlessPinned(client):
    registry = client.app.state.context.registry
    report = _Report()
    registry.SetRunReport(FAKE_CLIENT_ID, report)
    registry.SetRunReport(FAKE_CLIENT_ID, _Report("other"))
    client.put(RUN + "/pin", json={"pinned": True}).raise_for_status()
    later = time.time() + (7 * 86400) + 1
    registry.history.Prune(later)
    assert [run["runId"] for run in client.get(HISTORY).json()["runs"]] == ["abc"]
    client.put(RUN + "/pin", json={"pinned": False}).raise_for_status()
    registry.history.Prune(later)
    assert client.get(HISTORY).json()["runs"] == []
    assert client.get(ROOT + "/run_report").json()["report"] is None

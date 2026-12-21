"""Dashboard login: written before the code (security rules get their tests first). Every /api route but a short
allowlist needs a session; the first password comes from an open setup page; sessions live in a cookie and survive
restarts; a CLI reset drops the password, every session and every stored credential."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import OFFLINE_SOURCES, TEST_EMAIL, TEST_PASSWORD, OfflineIcons, OfflinePages
from fastapi.testclient import TestClient

from automaton_manager.auth.Reset import ResetLogin
from automaton_manager.auth.SecretStore import SecretStore
from automaton_manager.Main import Main
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig

COOKIE = "am_session"
# open without a session: what the login page, the health probe and a PC asking to pair need
OPEN_ROUTES = {("GET", "/api/health"), ("GET", "/api/auth"), ("POST", "/api/auth/setup"), ("POST", "/api/auth/login"),
               ("POST", "/api/pair/request"), ("GET", "/api/pair/request/{pollId}"),
               ("DELETE", "/api/pair/request/{pollId}"), ("GET", "/api/phone-access/probe/{nonce}"),
               ("GET", "/api/phone-access/hello/{nonce}")}
NEW_PASSWORD = "another-invented-pass"


def _App(dataDir: Path, config: ServerConfig | None = None):
    return CreateApp(config or ServerConfig(agentToken="test-token"), dataDir, webDir=dataDir / "no-web",
                     calendarSources=OFFLINE_SOURCES, iconFetcher=OfflineIcons, pageFetcher=OfflinePages)


@pytest.fixture
def fresh(tmp_path):
    """A manager that has never had a password, with no cookie."""
    with TestClient(_App(tmp_path / "data")) as testClient:
        yield testClient


def _Setup(testClient: TestClient, password: str = TEST_PASSWORD, email: str = TEST_EMAIL):
    return testClient.post("/api/auth/setup", json={"email": email, "password": password})


def test_AFreshManagerAsksForSetupAndOpensNothingElse(fresh):
    assert fresh.get("/api/auth").json() == {"setupRequired": True, "loggedIn": False, "email": None}
    assert fresh.get("/api/health").status_code == 200
    assert fresh.get("/api/calendar").status_code == 401
    assert fresh.get("/api/clients").status_code == 401


def test_SetupSetsThePasswordOnceAndLogsIn(fresh):
    answer = _Setup(fresh)
    assert answer.status_code == 200
    assert fresh.get("/api/auth").json() == {"setupRequired": False, "loggedIn": True, "email": TEST_EMAIL}
    assert fresh.get("/api/calendar").status_code == 200
    fresh.cookies.clear()
    assert _Setup(fresh, "someone-else-later").status_code == 409
    assert fresh.get("/api/calendar").status_code == 401


def test_SetupRefusesAShortPassword(fresh):
    assert _Setup(fresh, "short").status_code == 422
    assert fresh.get("/api/auth").json()["setupRequired"] is True


def _DataFolderBytes(dataDir: Path) -> list[tuple[Path, bytes]]:
    """Every file the manager wrote, read after the app stopped (on Windows a running app keeps some open). SQLite's
    -shm is only a shared-memory index, never data."""
    return [(path, path.read_bytes()) for path in dataDir.rglob("*")
            if path.is_file() and not path.name.endswith("-shm")]


def test_ThePasswordIsNotStoredInTheClear(tmp_path):
    with TestClient(_App(tmp_path / "data")) as testClient:
        _Setup(testClient)
    for path, content in _DataFolderBytes(tmp_path / "data"):
        assert TEST_PASSWORD.encode() not in content, path


def test_SessionCookieIsHttpOnlyAndStrict(fresh):
    header = _Setup(fresh).headers["set-cookie"].lower()
    assert header.startswith(f"{COOKIE}=")
    assert "httponly" in header
    assert "samesite=strict" in header
    assert "path=/" in header
    # plain HTTP is the user's choice (no proxy, no TLS): the cookie must still come back over it
    assert "secure" not in header


def test_BehindAnHttpsProxyTheCookieIsSecureWithNothingConfigured(fresh):
    answer = fresh.post("/api/auth/setup", json={"email": TEST_EMAIL, "password": TEST_PASSWORD}, headers={"X-Forwarded-Proto": "https"})
    assert "secure" in answer.headers["set-cookie"].lower()


def test_AForwardedAddressDoesNotDodgeTheLockout(fresh):
    _Setup(fresh)
    fresh.cookies.clear()
    answers = [fresh.post("/api/auth/login", json={"email": TEST_EMAIL, "password": f"wrong-{attempt}"},
                          headers={"X-Forwarded-For": f"10.0.0.{attempt}"}).status_code
               for attempt in range(11)]
    assert answers[-1] == 429


def test_LoginChecksThePassword(fresh):
    _Setup(fresh)
    fresh.cookies.clear()
    assert fresh.post("/api/auth/login", json={"email": TEST_EMAIL, "password": "wrong-password"}).status_code == 401
    assert fresh.get("/api/calendar").status_code == 401
    assert fresh.post("/api/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD}).status_code == 200
    assert fresh.get("/api/calendar").status_code == 200


def test_RepeatedFailuresLockLoginEvenForTheRightPassword(fresh):
    _Setup(fresh)
    fresh.cookies.clear()
    answers = [fresh.post("/api/auth/login", json={"email": TEST_EMAIL, "password": f"wrong-{attempt}"}).status_code
               for attempt in range(11)]
    assert answers[:10] == [401] * 10
    assert answers[-1] == 429
    locked = fresh.post("/api/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD})
    assert locked.status_code == 429
    assert "retry-after" in locked.headers


def test_LogoutEndsOnlyThatSession(fresh):
    other = _Setup(fresh).cookies[COOKIE]
    fresh.post("/api/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD})
    assert fresh.post("/api/auth/logout").status_code == 200
    assert fresh.get("/api/calendar").status_code == 401
    fresh.cookies.set(COOKIE, other)
    assert fresh.get("/api/calendar").status_code == 200


def test_ChangingThePasswordNeedsTheCurrentOneAndEndsOtherSessions(fresh):
    _Setup(fresh)
    other = fresh.post("/api/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD}).cookies[COOKIE]
    refused = fresh.put("/api/auth/password", json={"current": "wrong-password", "password": NEW_PASSWORD})
    assert refused.status_code == 401
    assert fresh.put("/api/auth/password", json={"current": TEST_PASSWORD, "password": NEW_PASSWORD}).status_code == 200
    # the caller stays logged in with a fresh cookie
    assert fresh.get("/api/calendar").status_code == 200
    stale = TestClient(fresh.app)
    stale.cookies.set(COOKIE, other)
    assert stale.get("/api/calendar").status_code == 401
    fresh.cookies.clear()
    assert fresh.post("/api/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD}).status_code == 401
    assert fresh.post("/api/auth/login", json={"email": TEST_EMAIL, "password": NEW_PASSWORD}).status_code == 200


def test_SessionsSurviveARestart(tmp_path):
    dataDir = tmp_path / "data"
    with TestClient(_App(dataDir)) as first:
        token = _Setup(first).cookies[COOKIE]
    with TestClient(_App(dataDir)) as second:
        second.cookies.set(COOKIE, token)
        assert second.get("/api/calendar").status_code == 200


def test_SessionTokensAreNotStoredInTheClear(tmp_path):
    with TestClient(_App(tmp_path / "data")) as testClient:
        token = _Setup(testClient).cookies[COOKIE]
    for path, content in _DataFolderBytes(tmp_path / "data"):
        assert token.encode() not in content, path


def test_AWriteFromAnotherOriginIsRefused(client):
    body = {"thresholds": {}}
    assert client.put("/api/thresholds", json=body, headers={"Origin": "http://evil.example"}).status_code == 403
    assert client.put("/api/thresholds", json=body, headers={"Origin": "http://testserver"}).status_code == 200
    # a read is not a forgery risk the Origin check is for
    assert client.get("/api/thresholds", headers={"Origin": "http://evil.example"}).status_code == 200


def test_EveryApiRouteButTheOpenOnesNeedsASession(fresh):
    _Setup(fresh)
    fresh.cookies.clear()
    checked = 0
    for route, operations in fresh.app.openapi()["paths"].items():
        if not route.startswith("/api/"):
            continue
        path = route.replace("{", "").replace("}", "")
        for method in (method.upper() for method in operations):
            if (method, route) in OPEN_ROUTES:
                continue
            answer = fresh.request(method, path, json={})
            assert answer.status_code == 401, f"{method} {route} answered {answer.status_code}"
            checked += 1
    assert checked > 30


def test_ResetDropsThePasswordSessionsAndCredentials(tmp_path):
    dataDir = tmp_path / "data"
    with TestClient(_App(dataDir)) as first:
        token = _Setup(first).cookies[COOKIE]
    SecretStore(dataDir).Set("hoyolab", {"ltuid": "000000001", "cookie": "invented-cookie"})
    ResetLogin(dataDir)
    assert SecretStore(dataDir).Get("hoyolab") is None
    with TestClient(_App(dataDir)) as second:
        assert second.get("/api/auth").json()["setupRequired"] is True
        second.cookies.set(COOKIE, token)
        assert second.get("/api/calendar").status_code == 401


def test_TheResetCommandRunsFromTheCommandLine(tmp_path):
    dataDir = tmp_path / "data"
    with TestClient(_App(dataDir)) as first:
        _Setup(first)
    assert Main(["--data-dir", str(dataDir), "reset-password"]) == 0
    with TestClient(_App(dataDir)) as second:
        assert second.get("/api/auth").json()["setupRequired"] is True


def test_ServerJsonCarriesNoLoginSecrets(tmp_path):
    dataDir = tmp_path / "data"
    serverConfig = ServerConfig(agentToken="test-token")
    with TestClient(_App(dataDir, serverConfig)) as testClient:
        _Setup(testClient)
    # saved here: the app only writes server.json from background jobs, which may not have run yet
    serverConfig.Save(dataDir)
    config = json.loads((dataDir / "server.json").read_text(encoding="utf-8"))
    assert not any(("password" in key.lower()) or ("session" in key.lower()) for key in config)


def test_SetupNeedsARealLookingEmail(fresh):
    for email in ("", "no-at-sign", "two@@example.com", "spaces in@example.com", "nodot@localhost"):
        assert _Setup(fresh, email=email).status_code == 422, email
    assert fresh.get("/api/auth").json()["setupRequired"] is True


def test_TheEmailIsCaseInsensitiveAndTrimmed(fresh):
    _Setup(fresh, email="  Tester@Example.COM ")
    assert fresh.get("/api/auth").json()["email"] == TEST_EMAIL
    fresh.cookies.clear()
    assert fresh.post("/api/auth/login", json={"email": "TESTER@example.com", "password": TEST_PASSWORD}).status_code == 200


def test_AWrongEmailLooksExactlyLikeAWrongPassword(fresh):
    _Setup(fresh)
    fresh.cookies.clear()
    wrongEmail = fresh.post("/api/auth/login", json={"email": "someone@example.com", "password": TEST_PASSWORD})
    wrongPassword = fresh.post("/api/auth/login", json={"email": TEST_EMAIL, "password": "wrong-password"})
    assert (wrongEmail.status_code, wrongEmail.json()) == (wrongPassword.status_code, wrongPassword.json())
    assert wrongEmail.status_code == 401


def test_WrongEmailsCountTowardsTheLockout(fresh):
    _Setup(fresh)
    fresh.cookies.clear()
    answers = [fresh.post("/api/auth/login", json={"email": f"guess{attempt}@example.com", "password": "x"}).status_code
               for attempt in range(11)]
    assert answers[-1] == 429


def test_TheUserIsStoredWithAnIdForMoreUsersLater(fresh, tmp_path):
    _Setup(fresh)
    stored = json.loads((tmp_path / "data" / "auth.json").read_text(encoding="utf-8"))
    [user] = stored["users"]
    assert user["email"] == TEST_EMAIL
    assert user["id"] != ""
    assert TEST_PASSWORD not in json.dumps(stored)


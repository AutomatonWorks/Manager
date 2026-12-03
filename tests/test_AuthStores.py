"""Stored credentials (HoYoLAB cookies and tokens from phase 5) are encrypted on disk with a key kept beside them,
and sessions slide: 30 days after the last use they are gone."""

from __future__ import annotations

import pytest

from automaton_manager.auth.SecretStore import SecretStore, SecretsUnreadable
from automaton_manager.auth.SessionStore import SESSION_DAYS, SessionStore

DAY = 86400
SECRET = {"ltuid": "000000001", "cookie": "invented-cookie-value"}


def test_SecretsRoundTripAndAreEncryptedOnDisk(tmp_path):
    store = SecretStore(tmp_path)
    store.Set("hoyolab", SECRET)
    assert SecretStore(tmp_path).Get("hoyolab") == SECRET
    for path in tmp_path.rglob("*"):
        assert b"invented-cookie-value" not in path.read_bytes(), path
        assert b"000000001" not in path.read_bytes(), path


def test_AMissingSecretIsNone(tmp_path):
    assert SecretStore(tmp_path).Get("hoyolab") is None


def test_SecretsWithoutTheirKeyAreRefusedNotReplaced(tmp_path):
    SecretStore(tmp_path).Set("hoyolab", SECRET)
    for key in tmp_path.glob("*.key"):
        key.unlink()
    with pytest.raises(SecretsUnreadable):
        SecretStore(tmp_path).Get("hoyolab")


def test_WipeForgetsEverySecret(tmp_path):
    store = SecretStore(tmp_path)
    store.Set("hoyolab", SECRET)
    store.Set("other", {"value": "x"})
    store.Wipe()
    assert SecretStore(tmp_path).Get("hoyolab") is None
    assert SecretStore(tmp_path).Get("other") is None


class _Clock:
    def __init__(self) -> None:
        self.now = 1_800_000_000.0

    def __call__(self) -> float:
        return self.now


def test_SessionsSlideAndExpireAfterThirtyDaysUnused(tmp_path):
    clock = _Clock()
    sessions = SessionStore(tmp_path, clock)
    token = sessions.Create("user-1")
    clock.now += (SESSION_DAYS - 1) * DAY
    assert sessions.IsValid(token)
    # that use pushed the deadline back
    clock.now += (SESSION_DAYS - 1) * DAY
    assert SessionStore(tmp_path, clock).IsValid(token)
    clock.now += (SESSION_DAYS + 1) * DAY
    assert not sessions.IsValid(token)


def test_SessionsCanBeRevokedOneOrAll(tmp_path):
    sessions = SessionStore(tmp_path, _Clock())
    first, second, third = sessions.Create("user-1"), sessions.Create("user-1"), sessions.Create("user-1")
    sessions.Revoke(first)
    assert not sessions.IsValid(first)
    assert sessions.IsValid(second)
    sessions.RevokeAll()
    assert not sessions.IsValid(second)
    assert not sessions.IsValid(third)
    assert not sessions.IsValid("")


def test_ASessionKnowsItsUser(tmp_path):
    sessions = SessionStore(tmp_path, _Clock())
    first, second = sessions.Create("user-1"), sessions.Create("user-2")
    assert (sessions.UserFor(first), sessions.UserFor(second)) == ("user-1", "user-2")
    assert sessions.UserFor("not-a-token") is None


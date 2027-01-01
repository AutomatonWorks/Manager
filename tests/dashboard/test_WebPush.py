"""Web Push security rules, written before the code: only the browsers' push services are ever posted to, every push
route needs a session (test_Auth covers new routes on its own), what Encrypt produces opens with the subscriber's key,
a push service saying the subscription is gone removes it, a login reset drops every subscription, and the VAPID key
file is owner-only. Nothing reaches the network: the HTTP post is injected. Endpoints and keys are invented."""

from __future__ import annotations

import base64
import json
import os
import struct
import sys
from pathlib import Path

import pytest
from conftest import OFFLINE_SOURCES, TEST_EMAIL, TEST_PASSWORD, LogIn, OfflineIcons, OfflinePages
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from fastapi.testclient import TestClient

from automaton_manager.auth import UserStore
from automaton_manager.auth.Reset import ResetLogin
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.webpush import Encryption, VapidKeys
from automaton_manager.webpush.PushSender import PushSender
from automaton_manager.webpush.Subscriptions import FILE_NAME as SUBSCRIPTIONS_FILE
from automaton_manager.webpush.Subscriptions import SubscriptionStore

ALLOWED_ENDPOINT = "https://fcm.googleapis.com/fcm/send/invented-subscriber-token-1"
OTHER_ALLOWED_ENDPOINT = "https://updates.push.services.mozilla.com/wpush/v2/invented-subscriber-token-2"
FOREIGN_ENDPOINTS = (
    "https://push.invalid/send/invented",
    "http://fcm.googleapis.com/fcm/send/invented",
    "https://fcm.googleapis.com.invalid/fcm/send/invented",
    "https://evilfcm.googleapis.com/fcm/send/invented",
    "file:///c:/invented",
    "",
)
INVENTED_AUTH = b"invented-auth-16"


def _B64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _UnB64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + ("=" * (-len(text) % 4)))


def _SubscriberKey() -> ec.EllipticCurvePrivateKey:
    return ec.generate_private_key(ec.SECP256R1())


def _PublicBytes(key: ec.EllipticCurvePrivateKey) -> bytes:
    return key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def _Subscription(endpoint: str, key: ec.EllipticCurvePrivateKey | None = None) -> dict:
    key = key or _SubscriberKey()
    return {"endpoint": endpoint, "keys": {"p256dh": _B64(_PublicBytes(key)), "auth": _B64(INVENTED_AUTH)}}


class RecordingPost:
    """Stands in for the HTTP post to a push service: records every call and answers with a fixed status."""

    def __init__(self, status: int = 201) -> None:
        self.status = status
        self.endpoints: list[str] = []

    def __call__(self, endpoint: str, body: bytes, headers: dict[str, str]) -> int:
        self.endpoints.append(endpoint)
        return self.status


def _App(dataDir: Path, post: RecordingPost):
    return CreateApp(ServerConfig(agentToken="test-token"), dataDir, webDir=dataDir / "no-web",
                     calendarSources=OFFLINE_SOURCES, iconFetcher=OfflineIcons, pageFetcher=OfflinePages,
                     pushPost=post)


def _StoredEndpoints(dataDir: Path) -> list[str]:
    return [subscription["endpoint"] for subscription in SubscriptionStore(dataDir).All()]


@pytest.mark.parametrize("endpoint", FOREIGN_ENDPOINTS)
def test_AnEndpointOutsideThePushServicesIsRefusedAndNeverPosted(tmp_path, endpoint):
    dataDir = tmp_path / "data"
    post = RecordingPost()
    with TestClient(_App(dataDir, post)) as testClient:
        LogIn(testClient)
        answer = testClient.post("/api/push/subscribe", json={"subscription": _Subscription(endpoint)})
        assert answer.status_code in (400, 422)
        assert testClient.post("/api/push/test").status_code == 400
    assert post.endpoints == []
    assert _StoredEndpoints(dataDir) == []


def test_AnEndpointUnderAPushServiceIsStoredForTheSessionsUser(tmp_path):
    dataDir = tmp_path / "data"
    post = RecordingPost()
    with TestClient(_App(dataDir, post)) as testClient:
        LogIn(testClient)
        answer = testClient.post("/api/push/subscribe", json={"subscription": _Subscription(ALLOWED_ENDPOINT)})
        assert answer.status_code == 200
        assert testClient.post("/api/push/test").json() == {"ok": True, "sent": 1}
    assert post.endpoints == [ALLOWED_ENDPOINT]
    [stored] = SubscriptionStore(dataDir).All()
    assert stored["endpoint"] == ALLOWED_ENDPOINT
    assert stored["userId"] == UserStore.Authenticate(dataDir, TEST_EMAIL, TEST_PASSWORD)


def test_AForeignEndpointAlreadyInTheFileIsNeverPosted(dataDir):
    # a hand-edited or older file: the allow-list is checked again at send time, not only at subscribe
    dataDir.mkdir(parents=True)
    foreign = _Subscription(FOREIGN_ENDPOINTS[0])
    (dataDir / SUBSCRIPTIONS_FILE).write_text(json.dumps([{**foreign, "userId": "u"}]), encoding="utf-8")
    post = RecordingPost()
    assert PushSender(dataDir, post).Notify("Invented title", "Invented body", "example") == 0
    assert post.endpoints == []


def _Decrypt(record: bytes, subscriberKey: ec.EllipticCurvePrivateKey, authSecret: bytes) -> bytes:
    """The browser's side of RFC 8291: one aes128gcm record opened with the subscriber's private key."""
    salt = record[:16]
    _, keyLength = struct.unpack("!IB", record[16:21])
    serverPublic = record[21:(21 + keyLength)]
    ciphertext = record[(21 + keyLength):]
    shared = subscriberKey.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),
                                                                                             serverPublic))
    info = b"WebPush: info\x00" + _PublicBytes(subscriberKey) + serverPublic
    ikm = HKDF(hashes.SHA256(), 32, salt=authSecret, info=info).derive(shared)
    cek = HKDF(hashes.SHA256(), 16, salt=salt, info=b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(hashes.SHA256(), 12, salt=salt, info=b"Content-Encoding: nonce\x00").derive(ikm)
    padded = AESGCM(cek).decrypt(nonce, ciphertext, None)
    assert padded.endswith(b"\x02")
    return padded[:-1]


def test_EncryptionRoundTripsWithTheSubscribersKey():
    subscriberKey = _SubscriberKey()
    plaintext = json.dumps({"title": "Invented title", "body": "Invented body"}).encode()
    record = Encryption.Encrypt(plaintext, _PublicBytes(subscriberKey), INVENTED_AUTH)
    assert _Decrypt(record, subscriberKey, INVENTED_AUTH) == plaintext


def test_TheSentBodyOpensWithTheSubscribersKey(dataDir):
    subscriberKey = _SubscriberKey()
    SubscriptionStore(dataDir).Add(_Subscription(ALLOWED_ENDPOINT, subscriberKey), "invented-user")
    bodies: list[bytes] = []

    def Post(endpoint: str, body: bytes, headers: dict[str, str]) -> int:
        bodies.append(body)
        return 201

    assert PushSender(dataDir, Post).Notify("Invented title", "Invented body", "example") == 1
    payload = json.loads(_Decrypt(bodies[0], subscriberKey, INVENTED_AUTH))
    assert payload["tag"] == "example"
    assert (payload["title"], payload["body"]) == ("Invented title", "Invented body")


def test_CloseNamesTheTagsAndSkipsApple(dataDir):
    subscriberKey = _SubscriberKey()
    store = SubscriptionStore(dataDir)
    store.Add(_Subscription(ALLOWED_ENDPOINT, subscriberKey), "invented-user")
    store.Add(_Subscription("https://web.push.apple.com/invented-subscriber-token-3"), "invented-user")
    posted: list[tuple[str, bytes]] = []

    def Post(endpoint: str, body: bytes, headers: dict[str, str]) -> int:
        posted.append((endpoint, body))
        return 201

    PushSender(dataDir, Post).Close(["note:a:Resin", "note:a:Expeditions"])
    [(endpoint, body)] = posted
    assert endpoint == ALLOWED_ENDPOINT
    assert json.loads(_Decrypt(body, subscriberKey, INVENTED_AUTH)) == {"close": ["note:a:Resin", "note:a:Expeditions"]}


@pytest.mark.parametrize("status", [404, 410])
def test_ASubscriptionThePushServiceCallsGoneIsRemoved(dataDir, status):
    store = SubscriptionStore(dataDir)
    store.Add(_Subscription(ALLOWED_ENDPOINT), "invented-user")
    store.Add(_Subscription(OTHER_ALLOWED_ENDPOINT), "invented-user")

    def Post(endpoint: str, body: bytes, headers: dict[str, str]) -> int:
        return status if (endpoint == ALLOWED_ENDPOINT) else 201

    assert PushSender(dataDir, Post).Notify("t", "b", "test") == 1
    assert _StoredEndpoints(dataDir) == [OTHER_ALLOWED_ENDPOINT]


@pytest.mark.parametrize("status", [400, 413, 429, 500, 503])
def test_OtherFailuresKeepTheSubscription(dataDir, status):
    SubscriptionStore(dataDir).Add(_Subscription(ALLOWED_ENDPOINT), "invented-user")
    assert PushSender(dataDir, RecordingPost(status)).Notify("t", "b", "test") == 0
    assert _StoredEndpoints(dataDir) == [ALLOWED_ENDPOINT]


def test_ANetworkFailureKeepsTheSubscription(dataDir):
    SubscriptionStore(dataDir).Add(_Subscription(ALLOWED_ENDPOINT), "invented-user")

    def Post(endpoint: str, body: bytes, headers: dict[str, str]) -> int:
        raise OSError("tests never reach the network")

    assert PushSender(dataDir, Post).Notify("t", "b", "test") == 0
    assert _StoredEndpoints(dataDir) == [ALLOWED_ENDPOINT]


def test_ResetPasswordDeletesTheSubscriptionsAndKeepsTheVapidKeys(tmp_path):
    dataDir = tmp_path / "data"
    with TestClient(_App(dataDir, RecordingPost())) as testClient:
        LogIn(testClient)
        testClient.post("/api/push/subscribe", json={"subscription": _Subscription(ALLOWED_ENDPOINT)})
        publicKey = testClient.get("/api/push/key").json()["key"]
    assert (dataDir / SUBSCRIPTIONS_FILE).is_file()
    ResetLogin(dataDir)
    assert not (dataDir / SUBSCRIPTIONS_FILE).exists()
    assert SubscriptionStore(dataDir).All() == []
    assert VapidKeys.LoadOrCreate(dataDir)["public"] == publicKey


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no POSIX file modes")
def test_TheVapidKeyFileIsOwnerOnly(dataDir):
    VapidKeys.LoadOrCreate(dataDir)
    mode = os.stat(dataDir / VapidKeys.FILE_NAME).st_mode & 0o777
    assert mode == 0o600


def test_ThePublicKeyIsAnUncompressedP256Point(client):
    key = _UnB64(client.get("/api/push/key").json()["key"])
    assert (len(key), key[0]) == (65, 4)

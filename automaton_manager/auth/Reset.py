"""The forgotten-password way back in, run on the server (`automaton-manager reset-password`). It also wipes every
stored credential, so whoever resets the login cannot use the HoYoLAB accounts others saved, and every push
subscription, so the browsers of the old login stop getting notifications (the VAPID keys stay)."""

from __future__ import annotations

from pathlib import Path

from automaton_manager.auth import UserStore
from automaton_manager.auth.SecretStore import SecretStore
from automaton_manager.auth.SessionStore import SessionStore
from automaton_manager.webpush.Subscriptions import SubscriptionStore


def ResetLogin(dataDir: Path) -> None:
    UserStore.Clear(dataDir)
    SessionStore(dataDir).RevokeAll()
    SecretStore(dataDir).Wipe()
    SubscriptionStore(dataDir).DeleteAll()

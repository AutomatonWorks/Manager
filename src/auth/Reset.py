"""The forgotten-password way back in, run on the server (`automaton-manager reset-password`). It also wipes every
stored credential, so whoever resets the login cannot use the HoYoLAB accounts others saved."""

from __future__ import annotations

from pathlib import Path

from automaton_manager.auth import PasswordStore
from automaton_manager.auth.SecretStore import SecretStore
from automaton_manager.auth.SessionStore import SessionStore


def ResetLogin(dataDir: Path) -> None:
    PasswordStore.Clear(dataDir)
    SessionStore(dataDir).RevokeAll()
    SecretStore(dataDir).Wipe()

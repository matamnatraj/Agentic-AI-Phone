"""Encryption for OAuth tokens at rest (DPR section 18)."""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken, MultiFernet


class TokenCipher:
    """MultiFernet: first key encrypts, all keys decrypt -> rotate by prepending a new key."""

    def __init__(self, keys: str) -> None:
        parts = [k.strip() for k in keys.split(",") if k.strip()]
        if not parts:
            raise ValueError("no encryption key configured")
        self._f = MultiFernet([Fernet(k.encode()) for k in parts])

    def encrypt(self, plaintext: str) -> str:
        return self._f.encrypt(plaintext.encode()).decode()

    def decrypt(self, token: str) -> str:
        try:
            return self._f.decrypt(token.encode()).decode()
        except InvalidToken as e:
            raise ValueError("token could not be decrypted") from e


def dev_key() -> str:
    """Process-local key for dev/test only. Tokens won't survive a restart."""
    return Fernet.generate_key().decode()

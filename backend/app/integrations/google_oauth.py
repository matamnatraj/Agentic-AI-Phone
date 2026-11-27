"""Google OAuth 2.0 (authorization code + PKCE), token refresh and revocation.

Scopes are requested incrementally per feature, so users on lower plans never
grant Gmail access. Gmail read/send scopes are Google "restricted" scopes:
production use needs OAuth verification and a CASA security assessment.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx
import jwt
from sqlalchemy.orm import Session

from app import models as m
from app.crypto import TokenCipher
from app.errors import AppError, ServiceUnavailable

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"

BASE_SCOPES = ["openid", "email"]
FEATURE_SCOPES = {
    "calendar": ["https://www.googleapis.com/auth/calendar.events"],
    "email": ["https://www.googleapis.com/auth/gmail.readonly", "https://www.googleapis.com/auth/gmail.send"],
}


class InvalidGrant(AppError):
    status, code = 400, "integration_reauth_required"


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


class GoogleOAuthClient:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str, http: httpx.Client) -> None:
        self.client_id, self.client_secret, self.redirect_uri, self.http = client_id, client_secret, redirect_uri, http

    @property
    def configured(self) -> bool:
        return bool(self.client_id and self.client_secret and self.redirect_uri)

    def authorization_url(self, state: str, code_challenge: str, scopes: list[str]) -> str:
        return AUTH_URL + "?" + urlencode({
            "client_id": self.client_id, "redirect_uri": self.redirect_uri, "response_type": "code",
            "scope": " ".join(scopes), "state": state, "access_type": "offline", "prompt": "consent",
            "include_granted_scopes": "true", "code_challenge": code_challenge, "code_challenge_method": "S256",
        })

    def _token_call(self, data: dict[str, str]) -> dict[str, Any]:
        try:
            r = self.http.post(TOKEN_URL, data={"client_id": self.client_id, "client_secret": self.client_secret,
                                                **data}, timeout=15)
        except httpx.HTTPError as e:
            raise ServiceUnavailable(f"Google token endpoint unreachable: {e}") from e
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if r.status_code >= 500:
            raise ServiceUnavailable("Google token endpoint error")
        if r.status_code != 200:
            if body.get("error") == "invalid_grant":
                raise InvalidGrant("Google access was revoked or expired; reconnect the account")
            raise AppError(f"Google token error: {body.get('error', r.status_code)}")
        return body

    def exchange_code(self, code: str, code_verifier: str) -> dict[str, Any]:
        return self._token_call({"grant_type": "authorization_code", "code": code,
                                 "code_verifier": code_verifier, "redirect_uri": self.redirect_uri})

    def refresh(self, refresh_token: str) -> dict[str, Any]:
        return self._token_call({"grant_type": "refresh_token", "refresh_token": refresh_token})

    def revoke(self, token: str) -> bool:
        try:
            return self.http.post(REVOKE_URL, data={"token": token}, timeout=10).status_code == 200
        except httpx.HTTPError:
            return False

    @staticmethod
    def email_from_id_token(id_token: str | None) -> str | None:
        if not id_token:
            return None
        # Received directly from Google's token endpoint over TLS, so signature checking is not required.
        claims = jwt.decode(id_token, options={"verify_signature": False})
        return claims.get("email")


class TokenSource:
    """Hands out a valid access token for one integration, refreshing and persisting as needed."""

    def __init__(self, db: Session, cipher: TokenCipher, oauth: GoogleOAuthClient, integration: m.Integration,
                 clock) -> None:
        self.db, self.cipher, self.oauth, self.integration, self.clock = db, cipher, oauth, integration, clock

    def _row(self) -> m.OAuthToken:
        row = self.db.get(m.OAuthToken, self.integration.id)
        if row is None:
            raise InvalidGrant("no stored token")
        return row

    def access_token(self, force_refresh: bool = False) -> str:
        row = self._row()
        if not force_refresh and row.expires_at and row.expires_at - timedelta(seconds=60) > self.clock():
            return self.cipher.decrypt(row.encrypted_access_token)
        if not row.encrypted_refresh_token:
            raise InvalidGrant("no refresh token; reconnect the account")
        try:
            tok = self.oauth.refresh(self.cipher.decrypt(row.encrypted_refresh_token))
        except InvalidGrant:
            self.integration.status = "error"
            self.db.flush()
            raise
        store_tokens(self.db, self.cipher, self.integration, tok, self.clock())
        return tok["access_token"]


def store_tokens(db: Session, cipher: TokenCipher, integration: m.Integration, tok: dict[str, Any],
                 now: datetime) -> None:
    row = db.get(m.OAuthToken, integration.id)
    if row is None:
        row = m.OAuthToken(integration_id=integration.id, encrypted_access_token="")
        db.add(row)
    row.encrypted_access_token = cipher.encrypt(tok["access_token"])
    if tok.get("refresh_token"):   # Google omits it on refresh; keep the old one
        row.encrypted_refresh_token = cipher.encrypt(tok["refresh_token"])
    row.expires_at = now + timedelta(seconds=int(tok.get("expires_in", 3600)))
    db.flush()

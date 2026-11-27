"""Identity: verify the bearer token at the API edge (DPR sections 8 and 18).

Firebase Auth issues ID tokens on the device (Google, Apple and email sign-in).
The backend only verifies them; it never handles passwords.
"""

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from typing import Protocol

import httpx
import jwt
from cryptography.x509 import load_pem_x509_certificate

from app.errors import ServiceUnavailable, Unauthorized

FIREBASE_CERTS_URL = "https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com"


@dataclass
class Identity:
    uid: str
    email: str | None = None
    email_verified: bool = False
    sign_in_provider: str | None = None


class TokenVerifier(Protocol):
    def verify(self, token: str) -> Identity: ...


class DevTokenVerifier:
    """Accepts `dev:<uid>[:<email>]`. Only allowed when APP_ENV is dev/test (enforced by Settings)."""

    PATTERN = re.compile(r"^dev:([A-Za-z0-9_\-]{1,64})(?::([^:\s]+@[^:\s]+))?$")

    def verify(self, token: str) -> Identity:
        match = self.PATTERN.match(token)
        if not match:
            raise Unauthorized("invalid token")
        return Identity(uid=match.group(1), email=match.group(2), email_verified=True, sign_in_provider="dev")


class FirebaseTokenVerifier:
    def __init__(self, project_id: str, http: httpx.Client, clock=time.time) -> None:
        if not project_id:
            raise ValueError("FIREBASE_PROJECT_ID is required")
        self.project_id, self.http, self.clock = project_id, http, clock
        self._keys: dict[str, object] = {}
        self._expires = 0.0
        self._lock = threading.Lock()

    def _public_keys(self) -> dict[str, object]:
        with self._lock:
            if self._keys and self.clock() < self._expires:
                return self._keys
            try:
                r = self.http.get(FIREBASE_CERTS_URL, timeout=10)
                r.raise_for_status()
            except httpx.HTTPError as e:
                if self._keys:          # serve stale keys rather than lock everyone out
                    return self._keys
                raise ServiceUnavailable("cannot fetch token signing keys") from e
            max_age = 3600
            m = re.search(r"max-age=(\d+)", r.headers.get("cache-control", ""))
            if m:
                max_age = int(m.group(1))
            self._keys = {kid: load_pem_x509_certificate(pem.encode()).public_key() for kid, pem in r.json().items()}
            self._expires = self.clock() + max_age
            return self._keys

    def verify(self, token: str) -> Identity:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as e:
            raise Unauthorized("malformed token") from e
        if header.get("alg") != "RS256":
            raise Unauthorized("unexpected token algorithm")
        key = self._public_keys().get(header.get("kid", ""))
        if key is None:
            raise Unauthorized("unknown signing key")
        try:
            claims = jwt.decode(token, key=key, algorithms=["RS256"], audience=self.project_id,
                                issuer=f"https://securetoken.google.com/{self.project_id}",
                                options={"require": ["exp", "iat", "sub", "aud", "iss"]}, leeway=30)
        except jwt.ExpiredSignatureError as e:
            raise Unauthorized("token expired") from e
        except jwt.PyJWTError as e:
            raise Unauthorized("invalid token") from e
        if not claims.get("sub") or len(claims["sub"]) > 128:
            raise Unauthorized("invalid subject")
        if claims.get("auth_time", 0) > self.clock() + 30:
            raise Unauthorized("invalid auth_time")
        return Identity(uid=claims["sub"], email=claims.get("email"),
                        email_verified=bool(claims.get("email_verified")),
                        sign_in_provider=(claims.get("firebase") or {}).get("sign_in_provider"))

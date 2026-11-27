"""In-app subscription verification and entitlements (DPR section 26).

The app never grants a plan on the device's word: every purchase token / signed
transaction is verified server-side, and store notifications keep it current.

* Google Play: Play Developer API `purchases.subscriptionsv2` with a service account.
* App Store: StoreKit 2 signed transactions (JWS), verified against Apple's
  certificate chain and a pinned Apple root CA fingerprint.
* Dev: `dev-purchase:<id>` tokens, only when BILLING_MODE=dev.
"""

from __future__ import annotations

import base64
import hashlib
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

import httpx
import jwt
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models as m
from app.errors import AppError, Conflict, ServiceUnavailable
from app.plans import PRODUCT_TO_PLAN


class InvalidPurchase(AppError):
    status, code = 400, "invalid_purchase"


@dataclass
class VerifiedPurchase:
    platform: str
    external_id: str           # stable per subscription: Play purchase token / Apple originalTransactionId
    product_id: str
    status: str                # active | grace | expired | revoked
    expires_at: datetime | None
    auto_renew: bool

    @property
    def plan(self) -> str:
        return PRODUCT_TO_PLAN.get(self.product_id, "free")


class PurchaseVerifier(Protocol):
    def verify(self, platform: str, product_id: str, token: str) -> VerifiedPurchase: ...


class DevPurchaseVerifier:
    def __init__(self, clock) -> None:
        self.clock = clock

    def verify(self, platform: str, product_id: str, token: str) -> VerifiedPurchase:
        if not token.startswith("dev-purchase:"):
            raise InvalidPurchase("dev billing accepts only dev-purchase:<id> tokens")
        if product_id not in PRODUCT_TO_PLAN:
            raise InvalidPurchase("unknown product")
        return VerifiedPurchase(platform, token, product_id, "active", self.clock() + timedelta(days=30), True)


# ----------------------------------------------------------------------------- Google Play

PLAY_STATE = {
    "SUBSCRIPTION_STATE_ACTIVE": "active", "SUBSCRIPTION_STATE_CANCELED": "active",   # active until expiry
    "SUBSCRIPTION_STATE_IN_GRACE_PERIOD": "grace", "SUBSCRIPTION_STATE_ON_HOLD": "expired",
    "SUBSCRIPTION_STATE_PAUSED": "expired", "SUBSCRIPTION_STATE_EXPIRED": "expired",
    "SUBSCRIPTION_STATE_PENDING": "expired",
}


class GooglePlayVerifier:
    API = "https://androidpublisher.googleapis.com/androidpublisher/v3/applications"
    SCOPE = "https://www.googleapis.com/auth/androidpublisher"

    def __init__(self, package: str, service_account_path: str, http: httpx.Client, clock) -> None:
        with open(service_account_path) as f:
            self.sa = json.load(f)
        self.package, self.http, self.clock = package, http, clock
        self._token, self._exp = "", 0.0

    def _access_token(self) -> str:
        if self._token and time.time() < self._exp - 60:
            return self._token
        now = int(time.time())
        assertion = jwt.encode({"iss": self.sa["client_email"], "scope": self.SCOPE, "aud": self.sa["token_uri"],
                                "iat": now, "exp": now + 3600}, self.sa["private_key"], algorithm="RS256")
        r = self.http.post(self.sa["token_uri"], timeout=10, data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion})
        if r.status_code != 200:
            raise ServiceUnavailable("Google Play authorization failed")
        self._token, self._exp = r.json()["access_token"], now + r.json().get("expires_in", 3600)
        return self._token

    def verify(self, platform: str, product_id: str, token: str) -> VerifiedPurchase:
        headers = {"Authorization": f"Bearer {self._access_token()}"}
        try:
            r = self.http.get(f"{self.API}/{self.package}/purchases/subscriptionsv2/tokens/{token}",
                              headers=headers, timeout=15)
        except httpx.HTTPError as e:
            raise ServiceUnavailable("Google Play unreachable") from e
        if r.status_code in (400, 404, 410):
            raise InvalidPurchase("purchase token not recognised by Google Play")
        if r.status_code != 200:
            raise ServiceUnavailable(f"Google Play error {r.status_code}")
        body = r.json()
        item = (body.get("lineItems") or [{}])[0]
        pid = item.get("productId", "")
        if pid not in PRODUCT_TO_PLAN:
            raise InvalidPurchase("unknown product")
        expires = item.get("expiryTime")
        expires_at = datetime.fromisoformat(expires.replace("Z", "+00:00")) if expires else None
        status = PLAY_STATE.get(body.get("subscriptionState", ""), "expired")
        if status == "active" and expires_at and expires_at <= self.clock():
            status = "expired"
        if body.get("acknowledgementState") == "ACKNOWLEDGEMENT_STATE_PENDING" and status in ("active", "grace"):
            # Unacknowledged purchases are refunded by Google after 3 days.
            self.http.post(f"{self.API}/{self.package}/purchases/subscriptions/{pid}/tokens/{token}:acknowledge",
                           headers=headers, json={}, timeout=15)
        return VerifiedPurchase("google_play", token, pid, status, expires_at,
                                bool((item.get("autoRenewingPlan") or {}).get("autoRenewEnabled")))


# ----------------------------------------------------------------------------- App Store

def _b64url(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _verify_cert_signature(cert: x509.Certificate, issuer: x509.Certificate) -> None:
    key = issuer.public_key()
    if isinstance(key, ec.EllipticCurvePublicKey):
        key.verify(cert.signature, cert.tbs_certificate_bytes, ec.ECDSA(cert.signature_hash_algorithm))
    elif isinstance(key, rsa.RSAPublicKey):
        key.verify(cert.signature, cert.tbs_certificate_bytes, padding.PKCS1v15(), cert.signature_hash_algorithm)
    else:
        raise InvalidPurchase("unsupported certificate key")


def verify_apple_jws(token: str, pinned_root_sha256: list[str], now: datetime) -> dict:
    """Verify a StoreKit 2 / App Store Server Notification JWS and return its payload."""
    if not pinned_root_sha256:
        raise ServiceUnavailable("APPLE_ROOT_CA_SHA256 is not configured")
    try:
        header_b64, payload_b64, _ = token.split(".")
        header = json.loads(_b64url(header_b64))
    except (ValueError, json.JSONDecodeError) as e:
        raise InvalidPurchase("malformed signed transaction") from e
    if header.get("alg") != "ES256" or not isinstance(header.get("x5c"), list) or len(header["x5c"]) < 2:
        raise InvalidPurchase("unexpected signed transaction header")
    chain = [x509.load_der_x509_certificate(base64.b64decode(c)) for c in header["x5c"]]
    root_fp = chain[-1].fingerprint(hashes.SHA256()).hex()
    if root_fp.lower() not in {p.lower().replace(":", "") for p in pinned_root_sha256}:
        raise InvalidPurchase("certificate chain does not end in the pinned Apple root")
    try:
        for cert, issuer in zip(chain, chain[1:], strict=False):
            _verify_cert_signature(cert, issuer)
            if not (cert.not_valid_before_utc <= now <= cert.not_valid_after_utc):
                raise InvalidPurchase("certificate outside validity period")
    except InvalidSignature as e:
        raise InvalidPurchase("certificate chain signature invalid") from e
    try:
        return jwt.decode(token, key=chain[0].public_key(), algorithms=["ES256"],
                          options={"verify_aud": False, "verify_exp": False})
    except jwt.PyJWTError as e:
        raise InvalidPurchase("signed transaction signature invalid") from e


class AppStoreVerifier:
    def __init__(self, bundle_id: str, pinned_root_sha256: list[str], clock) -> None:
        self.bundle_id, self.pinned, self.clock = bundle_id, pinned_root_sha256, clock

    def from_transaction(self, payload: dict) -> VerifiedPurchase:
        if payload.get("bundleId") != self.bundle_id:
            raise InvalidPurchase("transaction is for a different app")
        pid = payload.get("productId", "")
        if pid not in PRODUCT_TO_PLAN:
            raise InvalidPurchase("unknown product")
        expires_at = (datetime.fromtimestamp(payload["expiresDate"] / 1000, UTC)
                      if payload.get("expiresDate") else None)
        status = "active" if expires_at and expires_at > self.clock() else "expired"
        if payload.get("revocationDate"):
            status = "revoked"
        return VerifiedPurchase("app_store", str(payload["originalTransactionId"]), pid, status, expires_at, True)

    def verify(self, platform: str, product_id: str, token: str) -> VerifiedPurchase:
        return self.from_transaction(verify_apple_jws(token, self.pinned, self.clock()))


# ----------------------------------------------------------------------------- entitlements

def apply_purchase(db: Session, user_id: str, p: VerifiedPurchase) -> m.Subscription:
    owner = db.scalar(select(m.Subscription).where(m.Subscription.external_id == p.external_id))
    if owner is not None and owner.user_id != user_id:
        raise Conflict("this purchase is already linked to another account")
    sub = db.scalar(select(m.Subscription).where(m.Subscription.user_id == user_id))
    if sub is None:
        sub = m.Subscription(user_id=user_id)
        db.add(sub)
    _set(sub, p)
    db.flush()
    return sub


def _set(sub: m.Subscription, p: VerifiedPurchase) -> None:
    active = p.status in ("active", "grace")
    sub.plan = p.plan if active else "free"
    sub.status = p.status if active else p.status
    sub.platform, sub.product_id, sub.external_id = p.platform, p.product_id, p.external_id
    sub.current_period_end, sub.auto_renew = p.expires_at, p.auto_renew


def update_from_store(db: Session, p: VerifiedPurchase) -> m.Subscription | None:
    """Store notification for a known purchase -> refresh the linked subscription."""
    sub = db.scalar(select(m.Subscription).where(m.Subscription.external_id == p.external_id))
    if sub is not None:
        _set(sub, p)
        db.flush()
    return sub


def expire_lapsed(db: Session, now: datetime) -> int:
    """Safety net if a store notification is missed."""
    n = 0
    for sub in db.scalars(select(m.Subscription).where(m.Subscription.plan != "free",
                                                       m.Subscription.current_period_end.is_not(None),
                                                       m.Subscription.current_period_end < now - timedelta(days=3))):
        sub.plan, sub.status = "free", "expired"
        n += 1
    return n


def user_hash(user_id: str) -> str:
    return hashlib.sha256(user_id.encode()).hexdigest()

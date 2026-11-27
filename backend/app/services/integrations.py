"""Connecting and disconnecting Google (Calendar, Gmail) for a user."""

from __future__ import annotations

import secrets
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import models as m
from app.context import AppContext
from app.errors import AppError, NotFound, PlanRequired, ServiceUnavailable
from app.integrations.google_oauth import BASE_SCOPES, FEATURE_SCOPES, pkce_pair, store_tokens
from app.plans import plan_at_least
from app.services.usage import current_plan

FEATURE_MIN_PLAN = {"calendar": "starter", "email": "pro"}


def list_integrations(ctx: AppContext, db: Session, user_id: str) -> list[dict]:
    integ = db.scalar(select(m.Integration).where(m.Integration.user_id == user_id, m.Integration.provider == "google"))
    scopes = set(integ.scopes) if integ and integ.status == "connected" else set()
    plan = current_plan(db, user_id)
    out = []
    for feature, label in (("calendar", "Google Calendar"), ("email", "Gmail")):
        connected = set(FEATURE_SCOPES[feature]) <= scopes
        out.append({"id": f"google_{feature}", "name": label, "feature": feature,
                    "status": "connected" if connected else ("error" if integ and integ.status == "error" else
                                                             "demo" if ctx.mock_world else "not_connected"),
                    "account_email": integ.account_email if connected else None,
                    "available_on_plan": plan_at_least(plan, FEATURE_MIN_PLAN[feature]),
                    "min_plan": FEATURE_MIN_PLAN[feature]})
    out.append({"id": "whatsapp_share", "name": "WhatsApp sharing", "feature": "share", "status": "on_device",
                "account_email": None, "available_on_plan": True, "min_plan": "free"})
    return out


def start_connect(ctx: AppContext, db: Session, user_id: str, feature: str) -> str:
    if feature not in FEATURE_SCOPES:
        raise NotFound("unknown integration")
    if not plan_at_least(current_plan(db, user_id), FEATURE_MIN_PLAN[feature]):
        raise PlanRequired(f"Connecting this needs the {FEATURE_MIN_PLAN[feature]} plan",
                           min_plan=FEATURE_MIN_PLAN[feature])
    if not ctx.oauth.configured:
        raise ServiceUnavailable("Google sign-in is not configured on this server")
    integ = db.scalar(select(m.Integration).where(m.Integration.user_id == user_id, m.Integration.provider == "google"))
    scopes = sorted(set(BASE_SCOPES) | set(FEATURE_SCOPES[feature]) | set(integ.scopes if integ else []))
    verifier, challenge = pkce_pair()
    state = secrets.token_urlsafe(32)
    db.execute(delete(m.OAuthState).where(m.OAuthState.user_id == user_id))
    db.add(m.OAuthState(state=state, user_id=user_id, provider="google", code_verifier=verifier, scopes=scopes,
                        expires_at=ctx.clock() + timedelta(minutes=10)))
    db.flush()
    return ctx.oauth.authorization_url(state, challenge, scopes)


def complete_connect(ctx: AppContext, db: Session, state: str, code: str) -> m.Integration:
    row = db.get(m.OAuthState, state)
    if row is None or row.expires_at < ctx.clock():
        raise AppError("This sign-in link has expired. Please try connecting again.")
    db.delete(row)        # single use
    tok = ctx.oauth.exchange_code(code, row.code_verifier)
    granted = sorted(set(tok.get("scope", "").split()))
    integ = db.scalar(select(m.Integration).where(m.Integration.user_id == row.user_id,
                                                  m.Integration.provider == "google"))
    if integ is None:
        integ = m.Integration(user_id=row.user_id, provider="google")
        db.add(integ)
    integ.status, integ.scopes = "connected", granted
    integ.account_email = ctx.oauth.email_from_id_token(tok.get("id_token")) or integ.account_email
    db.flush()
    store_tokens(db, ctx.cipher, integ, tok, ctx.clock())
    return integ


def disconnect(ctx: AppContext, db: Session, user_id: str) -> int:
    integ = db.scalar(select(m.Integration).where(m.Integration.user_id == user_id, m.Integration.provider == "google"))
    if integ is None:
        raise NotFound("integration not found")
    revoked = revoke_tokens(ctx, db, integ)
    db.delete(integ)
    db.flush()
    return revoked


def revoke_tokens(ctx: AppContext, db: Session, integ: m.Integration) -> int:
    tok = db.get(m.OAuthToken, integ.id)
    if tok is None:
        return 0
    secret = tok.encrypted_refresh_token or tok.encrypted_access_token
    try:
        return int(ctx.oauth.revoke(ctx.cipher.decrypt(secret)))
    except ValueError:
        return 0

"""Integrations (OAuth), subscriptions + store webhooks, account export/deletion, health."""

from __future__ import annotations

import base64
import hmac
import html
import json
import logging
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from app import models as m
from app.api.deps import DB, Ctx, CurrentUser
from app.errors import AppError, Forbidden, ServiceUnavailable
from app.plans import PRODUCT_TO_PLAN
from app.services import account, integrations
from app.services.subscriptions import apply_purchase, update_from_store, verify_apple_jws

log = logging.getLogger(__name__)
router = APIRouter()


@router.get("/healthz")
def health():
    return {"ok": True}


@router.get("/readyz")
def ready(db: DB):
    db.execute(text("SELECT 1"))
    return {"ok": True}


# ------------------------------------------------------------------ integrations

@router.get("/v1/integrations")
def list_integrations(user: CurrentUser, db: DB, ctx: Ctx):
    return integrations.list_integrations(ctx, db, user.id)


@router.post("/v1/integrations/google/connect")
def connect_google(user: CurrentUser, db: DB, ctx: Ctx, feature: Literal["calendar", "email"]):
    """Returns the Google consent URL; the app opens it in a browser tab (ASWebAuthenticationSession / Custom Tab)."""
    return {"authorization_url": integrations.start_connect(ctx, db, user.id, feature)}


@router.get("/v1/integrations/google/callback", response_class=HTMLResponse, include_in_schema=False)
def google_callback(db: DB, ctx: Ctx, state: str = "", code: str = "", error: str = ""):
    if error or not code or not state:
        return HTMLResponse(_page("Not connected", "Google access was not granted. You can close this window."), 400)
    try:
        integrations.complete_connect(ctx, db, state, code)
    except AppError as e:
        return HTMLResponse(_page("Not connected", e.message), e.status)
    return HTMLResponse(_page("Connected", "Google is connected. Return to the app."))


def _page(title: str, msg: str) -> str:
    return (f"<!doctype html><meta name=viewport content='width=device-width'><title>{html.escape(title)}</title>"
            f"<body style='font-family:system-ui;padding:2rem'><h1>{html.escape(title)}</h1>"
            f"<p>{html.escape(msg)}</p></body>")


@router.delete("/v1/integrations/google", status_code=200)
def disconnect_google(user: CurrentUser, db: DB, ctx: Ctx):
    return {"disconnected": True, "tokens_revoked": integrations.disconnect(ctx, db, user.id)}


# ------------------------------------------------------------------ subscriptions

class PurchaseIn(BaseModel):
    platform: Literal["google_play", "app_store"]
    product_id: str = Field(max_length=200)
    token: str = Field(min_length=1, max_length=20000, description="Play purchase token or StoreKit 2 JWS")


def sub_view(s: m.Subscription | None) -> dict:
    if s is None:
        return {"plan": "free", "status": "active"}
    return {"plan": s.plan, "status": s.status, "platform": s.platform, "product_id": s.product_id,
            "current_period_end": s.current_period_end.isoformat() if s.current_period_end else None,
            "auto_renew": s.auto_renew}


@router.get("/v1/subscriptions")
def get_subscription(user: CurrentUser, db: DB):
    return sub_view(db.scalar(select(m.Subscription).where(m.Subscription.user_id == user.id)))


@router.post("/v1/subscriptions/verify")
def verify_purchase(body: PurchaseIn, user: CurrentUser, db: DB, ctx: Ctx):
    """Called after a purchase and on 'Restore purchases'."""
    verifier = ctx.purchase_verifiers.get(body.platform)
    if verifier is None:
        raise ServiceUnavailable(f"{body.platform} billing is not configured")
    if body.product_id not in PRODUCT_TO_PLAN:
        raise AppError("unknown product")
    purchase = verifier.verify(body.platform, body.product_id, body.token)
    return sub_view(apply_purchase(db, user.id, purchase))


def _check_webhook_secret(ctx, request: Request) -> None:
    expected = ctx.settings.webhook_shared_secret
    given = request.query_params.get("token", "")
    if not expected or not hmac.compare_digest(expected, given):
        raise Forbidden("bad webhook token")


@router.post("/webhooks/google-play", include_in_schema=False)
async def google_play_rtdn(request: Request, db: DB, ctx: Ctx):
    """Real-time developer notifications via Cloud Pub/Sub push."""
    _check_webhook_secret(ctx, request)
    body = await request.json()
    try:
        data = json.loads(base64.b64decode(body["message"]["data"]))
    except (KeyError, ValueError):
        raise AppError("malformed notification") from None
    note = data.get("subscriptionNotification")
    verifier = ctx.purchase_verifiers.get("google_play")
    if note and verifier:
        purchase = verifier.verify("google_play", note.get("subscriptionId", ""), note["purchaseToken"])
        update_from_store(db, purchase)
    return {"ok": True}   # 2xx so Pub/Sub does not redeliver


@router.post("/webhooks/app-store", include_in_schema=False)
async def app_store_notification(request: Request, db: DB, ctx: Ctx):
    """App Store Server Notifications v2: the payload itself is a signed JWS."""
    if ctx.apple is None:
        raise ServiceUnavailable("App Store billing is not configured")
    body = await request.json()
    payload = verify_apple_jws(body.get("signedPayload", ""), ctx.settings.apple_root_ca_sha256, ctx.clock())
    signed_txn = (payload.get("data") or {}).get("signedTransactionInfo")
    if signed_txn:
        txn = verify_apple_jws(signed_txn, ctx.settings.apple_root_ca_sha256, ctx.clock())
        update_from_store(db, ctx.apple.from_transaction(txn))
    return {"ok": True}


# ------------------------------------------------------------------ account

@router.get("/v1/account/export")
def export_account(user: CurrentUser, db: DB):
    return account.export(db, user)


class DeleteIn(BaseModel):
    confirm: Literal["DELETE"]


@router.post("/v1/account/deletion")
def delete_account(body: DeleteIn, user: CurrentUser, db: DB, ctx: Ctx):
    return account.delete_account(ctx, db, user)

"""Process-wide wiring. Everything external is injectable so tests can swap it."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app import models as m
from app.agent.domain import Approval, Run, utcnow
from app.agent.orchestrator import Limits, Orchestrator
from app.agent.planner import HybridPlanner, LLMPlanner, RuleBasedPlanner
from app.agent.store import SqlStore
from app.agent.tools.base import ToolRegistry
from app.agent.tools.builtin import build_registry
from app.auth import DevTokenVerifier, FirebaseTokenVerifier, TokenVerifier
from app.config import Settings
from app.crypto import TokenCipher, dev_key
from app.db import make_engine, make_sessionmaker
from app.integrations.google_oauth import GoogleOAuthClient
from app.llm.base import ChatModel, LLMResult, MeteredModel
from app.llm.fake import build_model
from app.providers.hub import ProviderResolver
from app.providers.mock import MockWorld
from app.services import usage
from app.services.push import LogPushSender, PushMessage, PushSender
from app.services.subscriptions import AppStoreVerifier, DevPurchaseVerifier, GooglePlayVerifier

log = logging.getLogger(__name__)


@dataclass
class AppContext:
    settings: Settings
    sessions: sessionmaker
    clock: Callable
    http: httpx.Client
    cipher: TokenCipher
    verifier: TokenVerifier
    oauth: GoogleOAuthClient
    model: ChatModel
    push: PushSender
    registry: ToolRegistry
    limits: Limits
    mock_world: MockWorld | None
    purchase_verifiers: dict[str, Any] = field(default_factory=dict)
    apple: AppStoreVerifier | None = None

    # ------------------------------------------------------------------ per request
    def providers(self, db: Session) -> ProviderResolver:
        return ProviderResolver(db, self.cipher, self.oauth, self.http, self.mock_world, self.clock)

    def metered_model(self, db: Session, user_id: str) -> MeteredModel:
        def on_usage(r: LLMResult) -> None:
            usage.record_llm(db, user_id, r.model, r.input_tokens, r.output_tokens, self.clock())
        return MeteredModel(self.model, on_usage)

    def planner(self, db: Session, user_id: str):
        rules = RuleBasedPlanner()
        if self.settings.planner == "rule":
            return rules
        llm = LLMPlanner(self.metered_model(db, user_id))
        return llm if self.settings.planner == "llm" else HybridPlanner(rules, llm)

    def orchestrator(self, db: Session, user_id: str) -> Orchestrator:
        return Orchestrator(SqlStore(db), self.registry, self.planner(db, user_id), self.providers(db),
                            self.clock, self.limits, on_approvals=lambda run, appr: self.notify_approvals(db, run, appr))

    def notify_approvals(self, db: Session, run: Run, approvals: list[Approval]) -> None:
        devices = db.scalars(select(m.Device).where(m.Device.user_id == run.user_id, m.Device.revoked_at.is_(None),
                                                    m.Device.push_token.is_not(None))).all()
        for d in devices:
            self.push.send(PushMessage(token=d.push_token, title="Approval needed",
                                       body=f"{len(approvals)} action(s) are waiting for your approval",
                                       data={"type": "approval", "run_id": run.id}))


def build_context(settings: Settings, *, clock: Callable = utcnow, http: httpx.Client | None = None,
                  model: ChatModel | None = None, push: PushSender | None = None,
                  engine=None) -> AppContext:
    settings.validate_for_runtime()
    http = http or httpx.Client(follow_redirects=False)
    engine = engine or make_engine(settings.database_url)
    if settings.auth_mode == "firebase":
        verifier: TokenVerifier = FirebaseTokenVerifier(settings.firebase_project_id, http)
    else:
        verifier = DevTokenVerifier()
    key = settings.token_encryption_key
    if not key:
        log.warning("TOKEN_ENCRYPTION_KEY not set: using a temporary key (dev only)")
        key = dev_key()
    purchase: dict[str, Any] = {}
    apple = None
    if settings.billing_mode == "live":
        if settings.google_play_package and settings.google_service_account_json:
            purchase["google_play"] = GooglePlayVerifier(settings.google_play_package,
                                                         settings.google_service_account_json, http, clock)
        if settings.apple_bundle_id:
            apple = AppStoreVerifier(settings.apple_bundle_id, settings.apple_root_ca_sha256, clock)
            purchase["app_store"] = apple
    else:
        dev = DevPurchaseVerifier(clock)
        purchase = {"google_play": dev, "app_store": dev}
    return AppContext(
        settings=settings, sessions=make_sessionmaker(engine), clock=clock, http=http, cipher=TokenCipher(key),
        verifier=verifier,
        oauth=GoogleOAuthClient(settings.google_client_id, settings.google_client_secret,
                                settings.google_redirect_uri, http),
        model=model or build_model(settings, http), push=push or LogPushSender(), registry=build_registry(),
        limits=Limits(approval_ttl=timedelta(hours=settings.approval_ttl_hours)),
        mock_world=MockWorld() if settings.demo_providers else None,
        purchase_verifiers=purchase, apple=apple)

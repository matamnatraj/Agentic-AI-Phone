from __future__ import annotations

import itertools
import os
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import Settings
from app.context import build_context
from app.db import Base, make_engine
from app.services.push import LogPushSender

# Sunday 29 Nov 2026, 09:00 India time -> "tomorrow" is Monday 30 Nov.
DEMO_NOW = datetime(2026, 11, 29, 3, 30, tzinfo=UTC)
_keys = itertools.count()


class FixedClock:
    def __init__(self, now: datetime = DEMO_NOW) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kw: float) -> None:
        self.now += timedelta(**kw)


def no_network(request: httpx.Request) -> httpx.Response:
    raise AssertionError(f"unexpected network call: {request.method} {request.url}")


def make_ctx(**overrides):
    settings = Settings(**{"env": "test", "database_url": os.environ.get("TEST_DATABASE_URL", "sqlite://"),
                           "rate_limit_per_minute": 10_000, **overrides.pop("settings", {})})
    engine = make_engine(settings.database_url)
    if engine.dialect.name == "postgresql":   # end sessions left open by earlier tests before resetting the schema
        with engine.connect() as conn:
            conn.execute(text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                              "WHERE datname = current_database() AND pid <> pg_backend_pid()"))
            conn.commit()
        engine.dispose()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    clock = overrides.pop("clock", FixedClock())
    http = overrides.pop("http", httpx.Client(transport=httpx.MockTransport(no_network)))
    return build_context(settings, clock=clock, http=http, push=LogPushSender(), engine=engine, **overrides)


@pytest.fixture
def ctx():
    return make_ctx()


@pytest.fixture
def client(ctx):
    from app.main import create_app
    return TestClient(create_app(ctx))


def auth(user: str = "alice", key: str | None = None, email: str | None = None) -> dict[str, str]:
    token = f"dev:{user}:{email or user + '@example.com'}"
    return {"Authorization": f"Bearer {token}", "Idempotency-Key": key or f"test-key-{next(_keys):06d}"}


def setup_user(client: TestClient, user: str = "alice", plan: str | None = "pro", tz: str = "Asia/Kolkata",
               name: str = "Alice") -> None:
    r = client.patch("/v1/users/me", json={"timezone": tz, "display_name": name}, headers=auth(user))
    assert r.status_code == 200, r.text
    if plan and plan != "free":
        r = client.post("/v1/subscriptions/verify", headers=auth(user), json={
            "platform": "google_play", "product_id": f"{plan}_monthly", "token": f"dev-purchase:{user}-{plan}"})
        assert r.status_code == 200, r.text


def start_run(client: TestClient, goal: str = "Prepare my day for tomorrow", user: str = "alice", key=None) -> dict:
    r = client.post("/v1/agents/runs", json={"goal": goal}, headers=auth(user, key))
    assert r.status_code == 201, r.text
    return r.json()


def approval_for(run: dict, tool: str) -> dict:
    return next(a for a in run["pending_approvals"] if a["tool"] == tool)


def decide(client: TestClient, approval_id: str, ok: bool, user: str = "alice") -> dict:
    r = client.post(f"/v1/approvals/{approval_id}/{'approve' if ok else 'reject'}", headers=auth(user))
    assert r.status_code == 200, r.text
    return r.json()

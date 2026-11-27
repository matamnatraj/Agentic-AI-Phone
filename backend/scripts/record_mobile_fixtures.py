"""Record real API responses into mobile/test/fixtures so the Flutter models are tested against the actual backend.

    python -m scripts.record_mobile_fixtures
"""

from __future__ import annotations

import json
import pathlib
import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.config import Settings
from app.context import build_context
from app.db import Base, make_engine
from app.main import create_app

NOW = datetime(2026, 11, 29, 3, 30, tzinfo=UTC)
OUT = pathlib.Path(__file__).resolve().parents[2] / "mobile" / "test" / "fixtures"


def main() -> None:
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    ctx = build_context(Settings(env="dev", database_url="sqlite://"), clock=lambda: NOW, engine=engine)
    c = TestClient(create_app(ctx))
    out: dict[str, object] = {}

    def call(name: str, method: str, path: str, **kw):
        headers = {"Authorization": "Bearer dev:alice:alice@example.com", "Idempotency-Key": uuid.uuid4().hex}
        r = c.request(method, path, headers=headers, **kw)
        assert r.status_code < 300 or name.startswith("error"), (name, r.status_code, r.text)
        out[name] = r.json() if r.content else None
        return out[name]

    call("profile", "PATCH", "/v1/users/me", json={"timezone": "Asia/Kolkata", "display_name": "Alice"})
    call("subscription_verify", "POST", "/v1/subscriptions/verify",
         json={"platform": "google_play", "product_id": "pro_monthly", "token": "dev-purchase:fixtures"})
    call("task_created", "POST", "/v1/tasks", json={"title": "Submit GST return", "due_at": "2026-11-30T17:00:00+05:30"})
    msg = call("chat_agent_reply", "POST", "/v1/chat/messages", json={"content": "Prepare my day for tomorrow"})
    call("run_awaiting", "GET", f"/v1/agents/runs/{msg['run_id']}")
    approvals = call("approvals_pending", "GET", "/v1/approvals")
    run = None
    for a in approvals:
        run = call("run_after_decision", "POST", f"/v1/approvals/{a['id']}/approve")
    call("conversation", "GET", f"/v1/conversations/{msg['conversation_id']}")
    call("conversations", "GET", "/v1/conversations")
    call("chat_plain_reply", "POST", "/v1/chat/messages", json={"content": "Tell me a joke"})
    call("runs", "GET", "/v1/agents/runs")
    call("tasks", "GET", "/v1/tasks", params={"status": "all"})
    remind = call("chat_reminder", "POST", "/v1/chat/messages", json={"content": "Remind me to call mom in 2 hours"})
    for a in call("approvals_reminder", "GET", "/v1/approvals"):
        call("run_reminder_done", "POST", f"/v1/approvals/{a['id']}/approve")
    call("reminders", "GET", "/v1/reminders")
    call("memory_added", "POST", "/v1/memory", json={"content": "Vegetarian", "memory_type": "profile"})
    call("memory", "GET", "/v1/memory")
    call("integrations", "GET", "/v1/integrations")
    call("plans", "GET", "/v1/plans")
    call("usage", "GET", "/v1/usage")
    call("subscription", "GET", "/v1/subscriptions")
    call("tools", "GET", "/v1/tools")
    call("me", "GET", "/v1/users/me")
    call("error_not_found", "GET", "/v1/agents/runs/00000000-0000-0000-0000-000000000000")
    assert run and remind
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "backend_responses.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {len(out)} responses to {OUT / 'backend_responses.json'}")


if __name__ == "__main__":
    main()

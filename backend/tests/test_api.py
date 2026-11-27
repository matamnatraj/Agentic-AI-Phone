"""Auth, tenant isolation, idempotency, quotas, account export/deletion, config safety."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import models as m
from app.config import Settings
from tests.conftest import approval_for, auth, make_ctx, setup_user, start_run


def test_requires_valid_token(client):
    assert client.get("/v1/users/me").status_code == 401
    r = client.get("/v1/users/me", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"


def test_first_request_provisions_free_account(client):
    me = client.get("/v1/users/me", headers=auth("newbie")).json()
    assert me["plan"] == "free" and me["email"] == "newbie@example.com" and me["display_name"] == "Newbie"


def test_profile_validation(client):
    r = client.patch("/v1/users/me", json={"timezone": "Mars/Olympus"}, headers=auth())
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    r = client.patch("/v1/users/me", json={"auto_approve_tools": ["email.send_reply"]}, headers=auth())
    assert r.status_code == 422          # high-risk tools can never be auto-approved


def test_idempotency_key_required_and_replays(client, ctx):
    setup_user(client)
    r = client.post("/v1/agents/runs", json={"goal": "Plan my day"}, headers={"Authorization": "Bearer dev:alice"})
    assert r.status_code == 422
    a = start_run(client, key="same-key-123")
    b = start_run(client, key="same-key-123")
    assert a["run_id"] == b["run_id"]
    r = client.post("/v1/agents/runs", json={"goal": "Something else"}, headers=auth(key="same-key-123"))
    assert r.status_code == 409
    with ctx.sessions() as db:
        assert db.scalar(select(func.count()).select_from(m.AgentRun)) == 1
        assert db.scalar(select(func.count()).select_from(m.UsageRecord).where(m.UsageRecord.kind == "agent_run")) == 1


def test_chat_idempotent_replay(client):
    setup_user(client, plan=None)
    h = auth(key="chat-key-0001")
    a = client.post("/v1/chat/messages", headers=h, json={"content": "hello"}).json()
    b = client.post("/v1/chat/messages", headers=h, json={"content": "hello"}).json()
    assert a["id"] == b["id"]
    assert client.get("/v1/usage", headers=auth()).json()["chat_messages"]["used"] == 1


def test_users_cannot_see_or_approve_each_others_work(client, ctx):
    setup_user(client)
    setup_user(client, "bob", tz="Europe/London", name="Bob")
    run = start_run(client)
    appr = approval_for(run, "email.send_reply")
    bob = auth("bob")
    assert client.get(f"/v1/agents/runs/{run['run_id']}", headers=bob).status_code == 404
    assert client.post(f"/v1/approvals/{appr['id']}/approve", headers=bob).status_code == 404
    assert client.get("/v1/approvals", headers=bob).json() == []
    assert client.get("/v1/audit", headers=bob).json()["entries"] == []
    task = client.post("/v1/tasks", headers=auth(), json={"title": "alice only"}).json()
    assert client.patch(f"/v1/tasks/{task['id']}", headers=bob, json={"status": "done"}).status_code == 404
    assert client.get("/v1/tasks", headers=bob).json() == []
    assert not ctx.mock_world.mail.sent


def test_double_decision_conflicts(client):
    setup_user(client)
    run = start_run(client)
    aid = approval_for(run, "tasks.create")["id"]
    assert client.post(f"/v1/approvals/{aid}/approve", headers=auth()).status_code == 200
    assert client.post(f"/v1/approvals/{aid}/reject", headers=auth()).status_code == 409


def test_cancel_run(client, ctx):
    setup_user(client)
    run = start_run(client)
    r = client.post(f"/v1/agents/runs/{run['run_id']}/cancel", headers=auth()).json()
    assert r["status"] == "cancelled" and r["pending_approvals"] == []
    assert client.post(f"/v1/agents/runs/{run['run_id']}/cancel", headers=auth()).status_code == 409


def test_monthly_quota_enforced(client):
    setup_user(client, plan=None)   # free: 10 agent runs
    for _ in range(10):
        start_run(client, goal="Plan my day")
    r = client.post("/v1/agents/runs", json={"goal": "Plan my day"}, headers=auth())
    assert r.status_code == 429 and r.json()["error"]["code"] == "quota_exceeded"
    assert r.json()["error"]["plan"] == "free"


def test_tasks_reminders_memory_crud(client):
    setup_user(client, plan=None)
    t = client.post("/v1/tasks", headers=auth(), json={"title": "Buy milk", "due_at": "2026-11-30T10:00:00+05:30"})
    assert t.status_code == 201
    tid = t.json()["id"]
    assert client.patch(f"/v1/tasks/{tid}", headers=auth(), json={"status": "done"}).json()["status"] == "done"
    assert client.get("/v1/tasks", headers=auth()).json() == []
    assert len(client.get("/v1/tasks?status=all", headers=auth()).json()) == 1
    assert client.post("/v1/reminders", headers=auth(), json={
        "text": "past", "scheduled_at": "2020-01-01T00:00:00Z"}).status_code == 400
    r = client.post("/v1/reminders", headers=auth(), json={"text": "x", "scheduled_at": "2026-12-01T00:00:00Z",
                                                            "task_id": tid})
    assert r.status_code == 201
    assert client.delete(f"/v1/reminders/{r.json()['id']}", headers=auth()).status_code == 204
    mem = client.post("/v1/memory", headers=auth(), json={"content": "Vegetarian", "memory_type": "profile"}).json()
    assert client.patch(f"/v1/memory/{mem['id']}", headers=auth(), json={"content": "Vegan"}).json()["content"] == "Vegan"
    client.patch("/v1/users/me", headers=auth(), json={"memory_enabled": False})
    assert client.get("/v1/memory", headers=auth()).json()["enabled"] is False
    assert client.delete("/v1/memory", headers=auth()).status_code == 204
    assert client.get("/v1/memory", headers=auth()).json()["items"] == []


def test_memory_off_blocks_agent_memory_save(client):
    setup_user(client, plan=None)
    client.patch("/v1/users/me", headers=auth(), json={"memory_enabled": False})
    msg = client.post("/v1/chat/messages", headers=auth(), json={"content": "Remember that I live in Pune"}).json()
    run = client.get(f"/v1/agents/runs/{msg['run_id']}", headers=auth()).json()
    run = client.post(f"/v1/approvals/{run['pending_approvals'][0]['id']}/approve", headers=auth()).json()
    assert run["steps"][0]["status"] == "failed" and "memory is turned off" in run["steps"][0]["error"]


def test_export_and_delete_account(client, ctx):
    setup_user(client)
    start_run(client)
    client.post("/v1/devices", headers=auth(), json={"platform": "ios", "push_token": "secret-token"})
    data = client.get("/v1/account/export", headers=auth()).json()
    assert data["user"]["email"] == "alice@example.com"
    assert len(data["agent_runs"]) == 1 and len(data["approvals"]) == 3
    assert "push_token" not in data["devices"][0]
    assert client.post("/v1/account/deletion", headers=auth(), json={"confirm": "nope"}).status_code == 422
    r = client.post("/v1/account/deletion", headers=auth(), json={"confirm": "DELETE"})
    assert r.status_code == 200 and r.json()["deleted"]
    with ctx.sessions() as db:
        for model in (m.User, m.AgentRun, m.AgentStep, m.ApprovalRequest, m.AuditLog, m.Device, m.Subscription,
                      m.UsageRecord, m.Message, m.Conversation):
            assert db.scalar(select(func.count()).select_from(model)) == 0, model.__tablename__
        assert db.scalar(select(func.count()).select_from(m.DeletionRecord)) == 1
    # Signing in again creates a fresh, empty account.
    assert client.get("/v1/agents/runs", headers=auth()).json() == []


def test_purchase_cannot_be_shared_between_accounts(client):
    setup_user(client, plan="pro")
    r = client.post("/v1/subscriptions/verify", headers=auth("bob"), json={
        "platform": "google_play", "product_id": "pro_monthly", "token": "dev-purchase:alice-pro"})
    assert r.status_code == 409
    assert client.get("/v1/subscriptions", headers=auth()).json()["plan"] == "pro"


def test_rate_limit():
    ctx = make_ctx(settings={"rate_limit_per_minute": 3})
    from app.main import create_app
    c = TestClient(create_app(ctx))
    codes = [c.get("/v1/plans", headers=auth()).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert c.get("/healthz").status_code == 200


def test_errors_carry_request_id(client):
    r = client.get("/v1/agents/runs/does-not-exist", headers={**auth(), "x-request-id": "req-42"})
    assert r.status_code == 404 and r.json()["error"]["request_id"] == "req-42"
    assert r.headers["x-request-id"] == "req-42"


@pytest.mark.parametrize("override,problem", [
    ({"auth_mode": "dev"}, "AUTH_MODE"), ({"billing_mode": "dev"}, "BILLING_MODE"),
    ({"demo_providers": True}, "DEMO_PROVIDERS"), ({"llm_provider": "fake"}, "LLM_PROVIDER"),
    ({"database_url": "sqlite:///x.db"}, "DATABASE_URL")])
def test_production_refuses_unsafe_config(override, problem):
    good = dict(env="production", auth_mode="firebase", firebase_project_id="p", token_encryption_key="k",
                database_url="postgresql://x", billing_mode="live", demo_providers=False, llm_provider="anthropic")
    Settings(**good).validate_for_runtime()
    with pytest.raises(RuntimeError, match=problem):
        Settings(**{**good, **override}).validate_for_runtime()


@pytest.mark.parametrize("method,path", [
    ("get", "/v1/agents/runs/bad-id"), ("post", "/v1/approvals/bad-id/approve"), ("get", "/v1/conversations/bad-id"),
    ("patch", "/v1/tasks/bad-id"), ("delete", "/v1/reminders/bad-id"), ("delete", "/v1/memory/bad-id"),
    ("delete", "/v1/devices/bad-id")])
def test_malformed_ids_are_404_not_500(client, method, path):
    kw = {"json": {"status": "done"}} if method == "patch" else {}
    r = getattr(client, method)(path, headers=auth(), **kw)
    assert r.status_code == 404, r.text

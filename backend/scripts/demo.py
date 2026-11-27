"""Walk through the product over the HTTP API, in-process (SQLite in memory, simulated Google, fixed clock).

    python -m scripts.demo            # approve everything
    python -m scripts.demo --reject   # decline the meeting; the dependent email is skipped
"""

from __future__ import annotations

import sys
import textwrap
import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.config import Settings
from app.context import build_context
from app.db import Base, make_engine
from app.main import create_app

NOW = datetime(2026, 11, 29, 3, 30, tzinfo=UTC)   # Sunday 09:00 in India


def main() -> None:
    reject = "--reject" in sys.argv
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    ctx = build_context(Settings(env="dev", database_url="sqlite://"), clock=lambda: NOW, engine=engine)
    c = TestClient(create_app(ctx))

    def h():
        return {"Authorization": "Bearer dev:alice:alice@example.com", "Idempotency-Key": uuid.uuid4().hex}

    c.patch("/v1/users/me", headers=h(), json={"timezone": "Asia/Kolkata", "display_name": "Alice"})
    c.post("/v1/subscriptions/verify", headers=h(), json={
        "platform": "google_play", "product_id": "pro_monthly", "token": "dev-purchase:demo"})
    c.post("/v1/tasks", headers=h(), json={"title": "Submit GST return", "due_at": "2026-11-30T17:00:00+05:30"})
    c.post("/v1/tasks", headers=h(), json={"title": "Review pitch deck", "due_at": "2026-11-30T12:00:00+05:30"})

    def say(text: str) -> dict:
        print(f'\nUSER: "{text}"')
        msg = c.post("/v1/chat/messages", headers=h(), json={"content": text}).json()
        print("ASSISTANT: " + msg["content"])
        return msg

    say("Remember that I prefer meetings between 11 and 5pm")
    for a in c.get("/v1/approvals", headers=h()).json():
        c.post(f"/v1/approvals/{a['id']}/approve", headers=h())
    print("  (approved) memory:", {i["key"]: i["content"] for i in c.get("/v1/memory", headers=h()).json()["items"]})

    msg = say("Prepare my day for tomorrow")
    print("\nAPPROVAL CARDS:")
    for a in c.get("/v1/approvals", headers=h()).json():
        act = a["proposed_action"]
        print(f"\n  [{a['risk_level'].upper()}] {a['tool']} - {act['reason']}\n      why: {act['rationale']}")
        for k, v in (act["preview"] or act["args"]).items():
            print(textwrap.indent(f"{k}: {v}", "      "))
    print()
    for a in c.get("/v1/approvals", headers=h()).json():
        ok = not (reject and a["tool"] == "calendar.create_event")
        print(f"USER {'approves' if ok else 'REJECTS '} {a['tool']}")
        c.post(f"/v1/approvals/{a['id']}/{'approve' if ok else 'reject'}", headers=h())

    conv = c.get(f"/v1/conversations/{msg['conversation_id']}", headers=h()).json()
    print("\nASSISTANT:\n" + textwrap.indent(conv["messages"][-1]["content"], "  "))
    audit = c.get("/v1/audit", headers=h()).json()
    print(f"\nAudit: {len(audit['entries'])} entries, hash chain valid = {audit['chain_valid']}")
    print("Usage:", c.get("/v1/usage", headers=h()).json()["agent_runs"])


if __name__ == "__main__":
    main()

"""Data export and account deletion (DPR Module 1 and Part G)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models as m
from app.context import AppContext
from app.services.integrations import revoke_tokens
from app.services.subscriptions import user_hash

EXPORT_TABLES = [
    ("profile", m.UserProfile), ("devices", m.Device), ("conversations", m.Conversation), ("messages", m.Message),
    ("memory", m.MemoryItem), ("integrations", m.Integration), ("agent_runs", m.AgentRun),
    ("agent_steps", m.AgentStep), ("approvals", m.ApprovalRequest), ("tasks", m.Task), ("reminders", m.Reminder),
    ("subscription", m.Subscription), ("usage", m.UsageRecord), ("audit_log", m.AuditLog),
]
SECRET_COLUMNS = {"push_token", "external_key"}


def _row(obj: Any) -> dict:
    out = {}
    for col in obj.__table__.columns:
        if col.name in SECRET_COLUMNS:
            continue
        v = getattr(obj, col.key)
        out[col.name] = v.isoformat() if hasattr(v, "isoformat") else v
    return out


def export(db: Session, user: m.User) -> dict:
    data: dict[str, Any] = {"user": {"id": user.id, "email": user.email, "created_at": user.created_at.isoformat()}}
    for name, model in EXPORT_TABLES:
        data[name] = [_row(r) for r in db.scalars(select(model).where(model.user_id == user.id))]
    return data   # OAuth tokens are never exported


def delete_account(ctx: AppContext, db: Session, user: m.User) -> dict:
    """Revoke third-party access, then delete every row (FK cascade). Keeps only a hashed tombstone."""
    requested = ctx.clock()
    revoked = 0
    for integ in db.scalars(select(m.Integration).where(m.Integration.user_id == user.id)):
        revoked += revoke_tokens(ctx, db, integ)
    db.add(m.DeletionRecord(user_hash=user_hash(user.id), requested_at=requested, completed_at=ctx.clock(),
                            tokens_revoked=revoked))
    db.delete(user)
    db.flush()
    return {"deleted": True, "tokens_revoked": revoked}

"""Usage metering and monthly quotas (DPR: AI usage quotas and cost monitoring from day one)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models as m
from app.errors import QuotaExceeded
from app.plans import get_plan


def month_start(now: datetime) -> datetime:
    now = now.astimezone(UTC)
    return datetime(now.year, now.month, 1, tzinfo=UTC)


def current_plan(db: Session, user_id: str) -> str:
    sub = db.scalar(select(m.Subscription).where(m.Subscription.user_id == user_id))
    return sub.plan if sub and sub.status in ("active", "grace") else "free"


def count(db: Session, user_id: str, kind: str, now: datetime) -> int:
    return db.scalar(select(func.count()).select_from(m.UsageRecord).where(
        m.UsageRecord.user_id == user_id, m.UsageRecord.kind == kind,
        m.UsageRecord.created_at >= month_start(now))) or 0


def usage_summary(db: Session, user_id: str, now: datetime) -> dict:
    plan = get_plan(current_plan(db, user_id))
    tokens = db.execute(select(func.coalesce(func.sum(m.UsageRecord.input_tokens), 0),
                               func.coalesce(func.sum(m.UsageRecord.output_tokens), 0)).where(
        m.UsageRecord.user_id == user_id, m.UsageRecord.created_at >= month_start(now))).one()
    return {
        "plan": plan.id, "period_start": month_start(now).isoformat(),
        "chat_messages": {"used": count(db, user_id, "chat_message", now), "limit": plan.chat_messages_per_month},
        "agent_runs": {"used": count(db, user_id, "agent_run", now), "limit": plan.agent_runs_per_month},
        "tokens": {"input": int(tokens[0]), "output": int(tokens[1])},
    }


def enforce_and_record(db: Session, user_id: str, kind: str, now: datetime) -> None:
    plan = get_plan(current_plan(db, user_id))
    limit = {"chat_message": plan.chat_messages_per_month, "agent_run": plan.agent_runs_per_month}[kind]
    if count(db, user_id, kind, now) >= limit:
        raise QuotaExceeded(f"Monthly {kind.replace('_', ' ')} limit for the {plan.name} plan reached",
                            plan=plan.id, limit=limit)
    db.add(m.UsageRecord(user_id=user_id, kind=kind, created_at=now))
    db.flush()


def record_llm(db: Session, user_id: str, model: str, input_tokens: int, output_tokens: int, now: datetime) -> None:
    db.add(m.UsageRecord(user_id=user_id, kind="llm_call", model=model, input_tokens=input_tokens,
                         output_tokens=output_tokens, created_at=now))

"""Database schema (DPR section 11).

Every user-owned table carries `user_id` with ON DELETE CASCADE, so deleting a
user row removes their data in one statement (account deletion, DPR Module 1).
UUID primary keys, UTC timestamps, indexes on user_id / status / time.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def uuid_str() -> str:
    return str(uuid.uuid4())


class UTCDateTime(TypeDecorator):
    """Timezone-aware UTC datetimes on every backend (SQLite drops tzinfo)."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetime")
        return value.astimezone(UTC)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


JSONType = JSON().with_variant(JSONB(), "postgresql")
UUID = Uuid(as_uuid=False)


def user_fk() -> Mapped[str]:
    return mapped_column(UUID, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    auth_uid: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(320))
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)


class UserProfile(Base):
    __tablename__ = "user_profiles"
    user_id: Mapped[str] = mapped_column(UUID, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    locale: Mapped[str] = mapped_column(String(20), default="en-IN", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    memory_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_approve_tools: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)


class Device(Base):
    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = user_fk()
    platform: Mapped[str] = mapped_column(String(10), nullable=False)          # android | ios
    push_token: Mapped[str | None] = mapped_column(String(4096))
    app_version: Mapped[str | None] = mapped_column(String(40))
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = user_fk()
    title: Mapped[str] = mapped_column(String(200), default="New conversation", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)
    __table_args__ = (Index("ix_conversations_user_updated", "user_id", "updated_at"),)


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    conversation_id: Mapped[str] = mapped_column(UUID, ForeignKey("conversations.id", ondelete="CASCADE"),
                                                 index=True, nullable=False)
    user_id: Mapped[str] = user_fk()
    role: Mapped[str] = mapped_column(String(20), nullable=False)               # user | assistant | system
    content: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str | None] = mapped_column(String(10))
    run_id: Mapped[str | None] = mapped_column(UUID)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class MemoryItem(Base):
    __tablename__ = "memory_items"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = user_fk()
    memory_type: Mapped[str] = mapped_column(String(20), nullable=False)        # profile | preference | task
    key: Mapped[str | None] = mapped_column(String(64))                         # machine-readable preference key
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(30), nullable=False)             # user_confirmed | agent_approved
    sensitivity: Mapped[str] = mapped_column(String(20), default="normal", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)


class Integration(Base):
    __tablename__ = "integrations"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = user_fk()
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="connected", nullable=False)  # connected | error | revoked
    scopes: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    account_email: Mapped[str | None] = mapped_column(String(320))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("user_id", "provider"),)


class OAuthToken(Base):
    __tablename__ = "oauth_tokens"
    integration_id: Mapped[str] = mapped_column(UUID, ForeignKey("integrations.id", ondelete="CASCADE"),
                                                primary_key=True)
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_refresh_token: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)


class OAuthState(Base):
    __tablename__ = "oauth_states"
    state: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = user_fk()
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    code_verifier: Mapped[str] = mapped_column(String(128), nullable=False)
    scopes: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = user_fk()
    conversation_id: Mapped[str | None] = mapped_column(UUID, ForeignKey("conversations.id", ondelete="SET NULL"))
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    status: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    planned_rounds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class AgentStep(Base):
    __tablename__ = "agent_steps"
    id: Mapped[str] = mapped_column(UUID, primary_key=True)
    run_id: Mapped[str] = mapped_column(UUID, ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True,
                                        nullable=False)
    user_id: Mapped[str] = user_fk()
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    round: Mapped[int] = mapped_column(Integer, nullable=False)
    tool: Mapped[str] = mapped_column(String(100), nullable=False)
    args: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    depends_on: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    risk_level: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    approval_id: Mapped[str | None] = mapped_column(UUID)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    error: Mapped[str | None] = mapped_column(Text)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"
    id: Mapped[str] = mapped_column(UUID, primary_key=True)
    user_id: Mapped[str] = user_fk()
    run_id: Mapped[str] = mapped_column(UUID, ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True,
                                        nullable=False)
    step_id: Mapped[str] = mapped_column(UUID, nullable=False)
    tool: Mapped[str] = mapped_column(String(100), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(10), nullable=False)
    proposed_action: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    args_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    user_id: Mapped[str] = mapped_column(UUID, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    scope: Mapped[str] = mapped_column(String(50), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = user_fk()
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(UTCDateTime, index=True)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)  # open | done
    source: Mapped[str] = mapped_column(String(20), default="user", nullable=False)  # user | agent
    external_key: Mapped[str | None] = mapped_column(String(200))                    # agent idempotency key
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("user_id", "external_key"),)


class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = user_fk()
    task_id: Mapped[str | None] = mapped_column(UUID, ForeignKey("tasks.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(String(500), nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="scheduled", nullable=False)  # scheduled|sent|cancelled|failed
    sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    external_key: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    __table_args__ = (Index("ix_reminders_due", "status", "scheduled_at"),
                      UniqueConstraint("user_id", "external_key"))


class Subscription(Base):
    __tablename__ = "subscriptions"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(UUID, ForeignKey("users.id", ondelete="CASCADE"), unique=True,
                                         nullable=False)
    plan: Mapped[str] = mapped_column(String(20), default="free", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)  # active|grace|expired|revoked
    platform: Mapped[str | None] = mapped_column(String(20))                           # google_play | app_store
    product_id: Mapped[str | None] = mapped_column(String(200))
    external_id: Mapped[str | None] = mapped_column(String(512), unique=True)          # purchase token / original txn id
    current_period_end: Mapped[datetime | None] = mapped_column(UTCDateTime)
    auto_renew: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)


class UsageRecord(Base):
    __tablename__ = "usage_records"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = user_fk()
    kind: Mapped[str] = mapped_column(String(30), nullable=False)       # chat_message | agent_run | llm_call
    model: Mapped[str | None] = mapped_column(String(100))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    __table_args__ = (Index("ix_usage_user_kind_time", "user_id", "kind", "created_at"),)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = user_fk()
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    run_id: Mapped[str | None] = mapped_column(UUID, index=True)
    event: Mapped[str] = mapped_column(String(60), nullable=False)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False)
    ts: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    __table_args__ = (UniqueConstraint("user_id", "seq"),)


class DeletionRecord(Base):
    """Proof that an account was deleted, without keeping who it was (hashed id only)."""
    __tablename__ = "deletion_records"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uuid_str)
    user_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    requested_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    tokens_revoked: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

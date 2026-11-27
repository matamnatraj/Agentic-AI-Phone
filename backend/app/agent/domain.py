"""Core domain types for the agent engine.

These mirror the DPR tables `agent_runs`, `agent_steps`, `approval_requests`
and `audit_logs`. In production they map onto PostgreSQL rows; here they are
Pydantic models held by an in-memory store.
"""

from __future__ import annotations

import enum
import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return str(uuid.uuid4())


def canonical_hash(data: Any) -> str:
    """Stable SHA-256 of JSON-serialisable data (used for approval binding)."""
    blob = json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RunStatus(str, enum.Enum):
    PLANNING = "planning"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def terminal(self) -> bool:
        return self in (RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.CANCELLED)


class StepStatus(str, enum.Enum):
    READY = "ready"                      # policy allows automatic execution
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    RUNNING = "running"
    SUCCEEDED = "succeeded"              # executed AND verified
    FAILED = "failed"
    REJECTED = "rejected"                # user said no
    EXPIRED = "expired"                  # approval timed out
    BLOCKED = "blocked"                  # policy / validation refused it
    SKIPPED = "skipped"                  # a dependency did not succeed
    CANCELLED = "cancelled"


class ApprovalStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class PlannedStep(BaseModel):
    """What a planner (rule-based or LLM) proposes. Untrusted until validated."""

    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    rationale: str = ""
    depends_on: list[int] = Field(default_factory=list)  # indices within the same round


class Step(BaseModel):
    id: str = Field(default_factory=new_id)
    run_id: str
    round: int
    tool: str
    args: dict[str, Any]
    rationale: str = ""
    depends_on: list[str] = Field(default_factory=list)
    risk_level: RiskLevel | None = None
    status: StepStatus
    approval_id: str | None = None
    attempts: int = 0
    output: dict[str, Any] | None = None
    error: str | None = None
    verified: bool = False
    created_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None


class Run(BaseModel):
    id: str = Field(default_factory=new_id)
    user_id: str
    conversation_id: str | None = None
    goal: str
    language: str = "en"
    status: RunStatus = RunStatus.PLANNING
    planned_rounds: int = 0
    steps: list[Step] = Field(default_factory=list)
    summary: str | None = None
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    def step(self, step_id: str) -> Step:
        for s in self.steps:
            if s.id == step_id:
                return s
        raise KeyError(step_id)

    def round_steps(self, round_: int) -> list[Step]:
        return [s for s in self.steps if s.round == round_]


class Approval(BaseModel):
    id: str = Field(default_factory=new_id)
    user_id: str
    run_id: str
    step_id: str
    tool: str
    risk_level: RiskLevel
    proposed_action: dict[str, Any]
    args_hash: str
    status: ApprovalStatus = ApprovalStatus.PENDING
    created_at: datetime
    expires_at: datetime
    decided_at: datetime | None = None


class AuditEntry(BaseModel):
    seq: int
    ts: datetime
    user_id: str
    run_id: str | None
    event: str
    detail: dict[str, Any]
    prev_hash: str
    hash: str


class UserProfile(BaseModel):
    user_id: str
    display_name: str
    timezone: str = "UTC"
    language: str = "en"
    plan: str = "free"
    # User-approved memory relevant to planning (DPR Module 4, "preference memory").
    preferences: dict[str, str] = Field(default_factory=dict)


class UserPolicy(BaseModel):
    """User-defined execution policy. Can only *relax* MEDIUM-risk tools."""

    auto_approve_tools: set[str] = Field(default_factory=set)

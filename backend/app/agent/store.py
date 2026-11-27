"""SQL persistence for the orchestrator. Every read is scoped by user_id (DPR principle 8)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models as m
from app.agent.domain import (
    Approval,
    ApprovalStatus,
    AuditEntry,
    RiskLevel,
    Run,
    RunStatus,
    Step,
    StepStatus,
    UserPolicy,
    UserProfile,
    canonical_hash,
)
from app.errors import Conflict, NotFound
from app.ids import valid_id

GENESIS = "0" * 64
_process_lock = threading.RLock()   # serialises runs within one process; FOR UPDATE handles other processes


class SqlStore:
    def __init__(self, db: Session) -> None:
        self.db = db
        self._audit_tail: dict[str, tuple[int, str]] = {}

    @property
    @contextmanager
    def lock(self) -> Iterator[None]:
        with _process_lock:
            yield

    # ---------------------------------------------------------------- users
    def profile(self, user_id: str) -> UserProfile:
        p = self.db.get(m.UserProfile, user_id)
        sub = self.db.scalar(select(m.Subscription).where(m.Subscription.user_id == user_id))
        prefs: dict[str, str] = {}
        if p is None or p.memory_enabled:
            for item in self.db.scalars(select(m.MemoryItem).where(
                    m.MemoryItem.user_id == user_id, m.MemoryItem.memory_type == "preference",
                    m.MemoryItem.key.is_not(None))):
                prefs[item.key] = item.content
        plan = sub.plan if sub and sub.status in ("active", "grace") else "free"
        if p is None:
            return UserProfile(user_id=user_id, display_name="", plan=plan, preferences=prefs)
        return UserProfile(user_id=user_id, display_name=p.display_name or "there", timezone=p.timezone,
                           language=p.language, plan=plan, preferences=prefs)

    def policy(self, user_id: str) -> UserPolicy:
        p = self.db.get(m.UserProfile, user_id)
        return UserPolicy(auto_approve_tools=set(p.auto_approve_tools if p else []))

    # ---------------------------------------------------------------- runs
    def save_run(self, run: Run) -> None:
        row = self.db.get(m.AgentRun, run.id)
        if row is None:
            row = m.AgentRun(id=run.id, user_id=run.user_id, created_at=run.created_at)
            self.db.add(row)
        row.conversation_id = run.conversation_id
        row.goal, row.language, row.status = run.goal, run.language, run.status.value
        row.planned_rounds, row.summary, row.result, row.error = run.planned_rounds, run.summary, run.result, run.error
        row.updated_at = run.updated_at
        existing = {s.id: s for s in self.db.scalars(select(m.AgentStep).where(m.AgentStep.run_id == run.id))}
        for seq, s in enumerate(run.steps):
            srow = existing.get(s.id)
            if srow is None:
                srow = m.AgentStep(id=s.id, run_id=run.id, user_id=run.user_id, created_at=s.created_at)
                self.db.add(srow)
            srow.seq, srow.round, srow.tool, srow.args = seq, s.round, s.tool, s.args
            srow.rationale, srow.depends_on = s.rationale, list(s.depends_on)
            srow.risk_level = s.risk_level.value if s.risk_level else None
            srow.status, srow.approval_id, srow.attempts = s.status.value, s.approval_id, s.attempts
            srow.output, srow.error, srow.verified, srow.finished_at = s.output, s.error, s.verified, s.finished_at
        self.db.flush()

    def get_run(self, user_id: str, run_id: str, for_update: bool = False) -> Run:
        if not valid_id(run_id):
            raise NotFound("run not found")
        q = select(m.AgentRun).where(m.AgentRun.id == run_id, m.AgentRun.user_id == user_id)
        if for_update and self.db.bind.dialect.name == "postgresql":
            q = q.with_for_update()
        row = self.db.scalar(q)
        if row is None:
            raise NotFound("run not found")  # same error for "missing" and "someone else's"
        steps = self.db.scalars(select(m.AgentStep).where(m.AgentStep.run_id == run_id).order_by(m.AgentStep.seq))
        return Run(id=row.id, user_id=row.user_id, conversation_id=row.conversation_id, goal=row.goal,
                   language=row.language, status=RunStatus(row.status), planned_rounds=row.planned_rounds,
                   summary=row.summary, result=row.result, error=row.error, created_at=row.created_at,
                   updated_at=row.updated_at,
                   steps=[Step(id=s.id, run_id=s.run_id, round=s.round, tool=s.tool, args=s.args,
                               rationale=s.rationale, depends_on=list(s.depends_on),
                               risk_level=RiskLevel(s.risk_level) if s.risk_level else None,
                               status=StepStatus(s.status), approval_id=s.approval_id, attempts=s.attempts,
                               output=s.output, error=s.error, verified=s.verified, created_at=s.created_at,
                               finished_at=s.finished_at) for s in steps])

    def list_runs(self, user_id: str, limit: int = 20) -> list[m.AgentRun]:
        return list(self.db.scalars(select(m.AgentRun).where(m.AgentRun.user_id == user_id)
                                    .order_by(m.AgentRun.created_at.desc()).limit(limit)))

    def claim_idempotency(self, user_id: str, key: str, scope: str, request: dict[str, Any], resource_id: str) -> str:
        h = canonical_hash({"scope": scope, **request})
        row = self.db.get(m.IdempotencyKey, (user_id, key))
        if row:
            if row.request_hash != h:
                raise Conflict("Idempotency-Key reused with a different request")
            return row.resource_id
        self.db.add(m.IdempotencyKey(user_id=user_id, key=key, scope=scope, request_hash=h, resource_id=resource_id))
        self.db.flush()
        return resource_id

    # ---------------------------------------------------------------- approvals
    def save_approval(self, a: Approval) -> None:
        row = self.db.get(m.ApprovalRequest, a.id)
        if row is None:
            row = m.ApprovalRequest(id=a.id, user_id=a.user_id, run_id=a.run_id, step_id=a.step_id, tool=a.tool,
                                    risk_level=a.risk_level.value, proposed_action=a.proposed_action,
                                    args_hash=a.args_hash, created_at=a.created_at, expires_at=a.expires_at)
            self.db.add(row)
        row.status, row.decided_at = a.status.value, a.decided_at
        self.db.flush()

    @staticmethod
    def _approval(row: m.ApprovalRequest) -> Approval:
        return Approval(id=row.id, user_id=row.user_id, run_id=row.run_id, step_id=row.step_id, tool=row.tool,
                        risk_level=RiskLevel(row.risk_level), proposed_action=row.proposed_action,
                        args_hash=row.args_hash, status=ApprovalStatus(row.status), created_at=row.created_at,
                        expires_at=row.expires_at, decided_at=row.decided_at)

    def get_approval(self, user_id: str, approval_id: str) -> Approval:
        row = self.db.get(m.ApprovalRequest, approval_id) if valid_id(approval_id) else None
        if row is None or row.user_id != user_id:
            raise NotFound("approval not found")
        return self._approval(row)

    def list_approvals(self, user_id: str, status: ApprovalStatus | None = None,
                       run_id: str | None = None) -> list[Approval]:
        q = select(m.ApprovalRequest).where(m.ApprovalRequest.user_id == user_id)
        if status is not None:
            q = q.where(m.ApprovalRequest.status == status.value)
        if run_id is not None:
            q = q.where(m.ApprovalRequest.run_id == run_id)
        return [self._approval(r) for r in self.db.scalars(q.order_by(m.ApprovalRequest.created_at))]

    # ---------------------------------------------------------------- audit (per-user hash chain)
    @staticmethod
    def _body(seq: int, ts: datetime, user_id: str, run_id: str | None, event: str, detail: dict, prev: str) -> dict:
        return {"seq": seq, "ts": ts.isoformat(), "user_id": user_id, "run_id": run_id, "event": event,
                "detail": detail, "prev_hash": prev}

    def audit(self, ts: datetime, user_id: str, run_id: str | None, event: str, **detail: Any) -> None:
        tail = self._audit_tail.get(user_id)
        if tail is None:
            last = self.db.scalar(select(m.AuditLog).where(m.AuditLog.user_id == user_id)
                                  .order_by(m.AuditLog.seq.desc()).limit(1))
            tail = (last.seq, last.hash) if last else (-1, GENESIS)
        seq, prev = tail[0] + 1, tail[1]
        ts = ts.astimezone(UTC)
        detail = _jsonable(detail)
        h = canonical_hash(self._body(seq, ts, user_id, run_id, event, detail, prev))
        self.db.add(m.AuditLog(user_id=user_id, seq=seq, run_id=run_id, event=event, detail=detail,
                               prev_hash=prev, hash=h, ts=ts))
        self._audit_tail[user_id] = (seq, h)

    def audit_for(self, user_id: str, run_id: str | None = None) -> list[AuditEntry]:
        self.db.flush()
        q = select(m.AuditLog).where(m.AuditLog.user_id == user_id)
        if run_id:
            q = q.where(m.AuditLog.run_id == run_id)
        return [AuditEntry(seq=r.seq, ts=r.ts, user_id=r.user_id, run_id=r.run_id, event=r.event, detail=r.detail,
                           prev_hash=r.prev_hash, hash=r.hash) for r in self.db.scalars(q.order_by(m.AuditLog.seq))]

    def verify_audit_chain(self, user_id: str) -> bool:
        prev = GENESIS
        for e in self.audit_for(user_id):
            if e.prev_hash != prev or canonical_hash(
                    self._body(e.seq, e.ts, e.user_id, e.run_id, e.event, e.detail, e.prev_hash)) != e.hash:
                return False
            prev = e.hash
        return True


def _jsonable(v: Any) -> Any:
    import json
    return json.loads(json.dumps(v, default=str))

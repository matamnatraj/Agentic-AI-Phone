"""Agent orchestrator: a bounded, deterministic state machine (DPR sections 3 and 9).

    PLANNING -> (AWAITING_APPROVAL) -> EXECUTING -> PLANNING -> ... -> COMPLETED
                                                                   \\-> FAILED / CANCELLED

Each planning round asks the planner for a batch of steps. Every step is
validated against its tool schema and passed through the policy engine before
anything runs. Steps needing approval are grouped into one approval batch per
round. Execution retries transient failures with the same idempotency key and
marks a step SUCCEEDED only after the tool's verifier re-reads the provider.
The final report is built from step records, never from model text.

Persistence goes through a `store` (app.agent.store.SqlStore); every state
change is saved explicitly, so the same code works across processes.
"""

from __future__ import annotations

import logging
import time as _time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from pydantic import ValidationError

from app.agent import policy
from app.agent.domain import (
    Approval,
    ApprovalStatus,
    PlannedStep,
    RiskLevel,
    Run,
    RunStatus,
    Step,
    StepStatus,
    canonical_hash,
    utcnow,
)
from app.agent.planner import Observation, Planner, PlanningContext, PlanningError
from app.agent.tools.base import ToolContext, ToolError, ToolRegistry
from app.errors import Conflict

log = logging.getLogger(__name__)
Clock = Callable[[], datetime]
ProviderFactory = Callable[[str], Any]   # user_id -> object exposing .calendar / .mail / .tasks / ...

PENDING = (StepStatus.READY, StepStatus.AWAITING_APPROVAL, StepStatus.APPROVED)


@dataclass
class Limits:
    max_rounds: int = 4            # planning rounds per run
    max_steps: int = 20            # total steps per run
    max_attempts: int = 3          # per step, transient errors only
    retry_backoff_s: float = 0.0   # base backoff; exponential
    approval_ttl: timedelta = timedelta(hours=24)


class Orchestrator:
    def __init__(self, store: Any, registry: ToolRegistry, planner: Planner, providers: ProviderFactory,
                 clock: Clock = utcnow, limits: Limits | None = None,
                 on_approvals: Callable[[Run, list[Approval]], None] | None = None) -> None:
        self.store, self.registry, self.planner = store, registry, planner
        self.providers, self.clock, self.limits = providers, clock, limits or Limits()
        self.on_approvals = on_approvals   # e.g. push notification to the user's devices

    # ------------------------------------------------------------------ public API

    def start_run(self, user_id: str, goal: str, language: str = "en", idempotency_key: str | None = None,
                  conversation_id: str | None = None) -> Run:
        with self.store.lock:
            run = Run(user_id=user_id, goal=goal, language=language, conversation_id=conversation_id,
                      created_at=self.clock(), updated_at=self.clock())
            if idempotency_key:
                run_id = self.store.claim_idempotency(
                    user_id, idempotency_key, "agent_run", {"goal": goal, "language": language}, run.id)
                if run_id != run.id:
                    return self.store.get_run(user_id, run_id)
            self.store.save_run(run)
            self._audit(run, "run.created", goal=goal)
        return self.advance(user_id, run.id)

    def decide(self, user_id: str, approval_id: str, approve: bool) -> Run:
        with self.store.lock:
            appr = self.store.get_approval(user_id, approval_id)
            run = self.store.get_run(user_id, appr.run_id, for_update=True)
            self._expire_approvals(run)
            appr = self.store.get_approval(user_id, approval_id)
            if appr.status is not ApprovalStatus.PENDING:
                raise Conflict(f"approval is already {appr.status.value}")
            step = run.step(appr.step_id)
            appr.status = ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
            appr.decided_at = self.clock()
            self.store.save_approval(appr)
            step.status = StepStatus.APPROVED if approve else StepStatus.REJECTED
            if not approve:
                step.finished_at = self.clock()
            self._audit(run, f"approval.{appr.status.value}", approval_id=appr.id, step_id=step.id,
                        tool=step.tool)
            self.store.save_run(run)
        return self.advance(user_id, run.id)

    def cancel(self, user_id: str, run_id: str) -> Run:
        with self.store.lock:
            run = self.store.get_run(user_id, run_id, for_update=True)
            if run.status.terminal:
                raise Conflict(f"run is already {run.status.value}")
            self._cancel_pending(run)
            run.status = RunStatus.CANCELLED
            self._finalize(run, summarize=False)
            self._audit(run, "run.cancelled")
            run.updated_at = self.clock()
            self.store.save_run(run)
            return run

    def advance(self, user_id: str, run_id: str) -> Run:
        """Drive the state machine until it needs the user or reaches a terminal state."""
        with self.store.lock:
            run = self.store.get_run(user_id, run_id, for_update=True)
            guard = 0
            while not run.status.terminal:
                guard += 1
                if guard > 4 * self.limits.max_rounds + 4:  # belt and braces against bugs
                    self._fail(run, "internal_loop_guard")
                    break
                if run.status is RunStatus.PLANNING:
                    self._plan_round(run)
                elif run.status is RunStatus.AWAITING_APPROVAL:
                    self._expire_approvals(run)
                    if any(s.status is StepStatus.AWAITING_APPROVAL for s in self._current(run)):
                        break  # wait for the user
                    run.status = RunStatus.EXECUTING
                elif run.status is RunStatus.EXECUTING:
                    self._execute_round(run)
                    if not run.status.terminal:
                        run.status = RunStatus.PLANNING
            run.updated_at = self.clock()
            self.store.save_run(run)
            return run

    # ------------------------------------------------------------------ planning

    def _ctx(self, run: Run) -> PlanningContext:
        obs = [Observation(round=s.round, step_id=s.id, tool=s.tool, args=s.args, status=s.status.value,
                           output=s.output, error=s.error)
               for s in run.steps if s.status not in PENDING]
        profile = self.store.profile(run.user_id)
        tools = [t.describe() for t in self.registry.all()
                 if policy.evaluate(t, self.store.policy(run.user_id), profile.plan)[0] is not policy.Decision.BLOCK]
        return PlanningContext(run_id=run.id, goal=run.goal, language=run.language, now=self.clock(),
                               profile=profile, round=run.planned_rounds, observations=obs, tools=tools)

    def _current(self, run: Run) -> list[Step]:
        return run.round_steps(run.planned_rounds - 1)

    def _plan_round(self, run: Run) -> None:
        if run.planned_rounds >= self.limits.max_rounds:
            self._fail(run, f"round_limit_exceeded: goal not finished after {self.limits.max_rounds} rounds")
            return
        try:
            planned = self.planner.plan(self._ctx(run))
        except PlanningError as e:
            self._fail(run, f"planning_failed: {e}")
            return
        except Exception:  # a broken model adapter must not take the run down silently
            log.exception("planner crashed")
            self._fail(run, "planning_failed: internal error")
            return

        if not planned:
            run.status = RunStatus.COMPLETED
            self._finalize(run, summarize=True)
            self._audit(run, "run.completed", result=run.result)
            return
        if len(run.steps) + len(planned) > self.limits.max_steps:
            self._fail(run, f"step_limit_exceeded: plan would exceed {self.limits.max_steps} steps")
            return

        round_ = run.planned_rounds
        run.planned_rounds += 1
        user_policy = self.store.policy(run.user_id)
        plan = self.store.profile(run.user_id).plan
        new_steps: list[Step] = []
        new_approvals: list[Approval] = []
        for idx, p in enumerate(planned):
            step, appr = self._admit(run, round_, p, user_policy, plan)
            deps = [d for d in p.depends_on if 0 <= d < idx]
            step.depends_on = [new_steps[d].id for d in deps]
            new_steps.append(step)
            run.steps.append(step)
            if appr:
                new_approvals.append(appr)
        self._audit(run, "round.planned", round=round_,
                    steps=[{"id": s.id, "tool": s.tool, "status": s.status.value} for s in new_steps])
        if new_approvals:
            run.status = RunStatus.AWAITING_APPROVAL
            if self.on_approvals:
                try:
                    self.on_approvals(run, new_approvals)
                except Exception:
                    log.exception("approval notification failed")
        else:
            run.status = RunStatus.EXECUTING

    def _admit(self, run: Run, round_: int, p: PlannedStep, user_policy, plan: str) -> tuple[Step, Approval | None]:
        """Validate one proposed step and decide AUTO / APPROVAL / BLOCK."""
        spec = self.registry.get(p.tool)
        if spec is None:
            return Step(run_id=run.id, round=round_, tool=p.tool, args={}, rationale=p.rationale,
                        status=StepStatus.BLOCKED, error="unknown_tool", created_at=self.clock(),
                        finished_at=self.clock()), None
        try:
            args_model = spec.input_model.model_validate(p.args)
        except ValidationError as e:
            return Step(run_id=run.id, round=round_, tool=p.tool, args={}, rationale=p.rationale,
                        risk_level=spec.risk_level, status=StepStatus.BLOCKED, created_at=self.clock(),
                        error=f"invalid_arguments: {e.errors(include_url=False, include_input=False)}",
                        finished_at=self.clock()), None
        args = args_model.model_dump(mode="json")  # canonical form; this is what gets approved
        step = Step(run_id=run.id, round=round_, tool=p.tool, args=args, rationale=p.rationale,
                    risk_level=spec.risk_level, status=StepStatus.READY, created_at=self.clock())

        decision, reason = policy.evaluate(spec, user_policy, plan)
        if decision is policy.Decision.BLOCK:
            step.status, step.error, step.finished_at = StepStatus.BLOCKED, f"policy: {reason}", self.clock()
            self._audit(run, "step.blocked", step_id=step.id, tool=p.tool, reason=reason)
            return step, None
        if decision is policy.Decision.REQUIRE_APPROVAL:
            preview: dict[str, Any] = {}
            if spec.previewer:
                try:
                    preview = spec.previewer(self._tool_ctx(run, step), args_model)
                except ToolError as e:
                    step.status, step.error, step.finished_at = StepStatus.BLOCKED, f"preview_failed: {e}", self.clock()
                    return step, None
            now = self.clock()
            appr = Approval(user_id=run.user_id, run_id=run.id, step_id=step.id, tool=spec.name,
                            risk_level=spec.risk_level, args_hash=canonical_hash(args),
                            proposed_action={"tool": spec.name, "description": spec.description,
                                             "args": args, "preview": preview, "reason": reason,
                                             "rationale": p.rationale},
                            created_at=now, expires_at=now + self.limits.approval_ttl)
            step.status, step.approval_id = StepStatus.AWAITING_APPROVAL, appr.id
            self.store.save_approval(appr)
            self._audit(run, "approval.requested", approval_id=appr.id, step_id=step.id, tool=spec.name)
            return step, appr
        return step, None

    def _expire_approvals(self, run: Run) -> None:
        now = self.clock()
        for s in run.steps:
            if s.status is StepStatus.AWAITING_APPROVAL and s.approval_id:
                a = self.store.get_approval(run.user_id, s.approval_id)
                if a.status is ApprovalStatus.PENDING and now >= a.expires_at:
                    a.status, s.status, s.finished_at = ApprovalStatus.EXPIRED, StepStatus.EXPIRED, now
                    self.store.save_approval(a)
                    self._audit(run, "approval.expired", approval_id=a.id, step_id=s.id)

    def _cancel_pending(self, run: Run) -> None:
        for s in run.steps:
            if s.status in PENDING:
                s.status, s.finished_at = StepStatus.CANCELLED, self.clock()
                if s.approval_id:
                    a = self.store.get_approval(run.user_id, s.approval_id)
                    if a.status is ApprovalStatus.PENDING:
                        a.status = ApprovalStatus.CANCELLED
                        self.store.save_approval(a)

    # ------------------------------------------------------------------ execution

    def _tool_ctx(self, run: Run, step: Step) -> ToolContext:
        return ToolContext(user_id=run.user_id, run_id=run.id, step_id=step.id,
                           idempotency_key=f"{run.id}:{step.id}", now=self.clock(),
                           providers=self.providers(run.user_id))

    def _execute_round(self, run: Run) -> None:
        for step in self._current(run):
            if step.status not in (StepStatus.READY, StepStatus.APPROVED):
                continue
            unmet = [d for d in step.depends_on if run.step(d).status is not StepStatus.SUCCEEDED]
            if unmet:
                step.status, step.error, step.finished_at = StepStatus.SKIPPED, "dependency_not_met", self.clock()
                self._audit(run, "step.skipped", step_id=step.id, tool=step.tool, unmet=unmet)
                continue
            self._execute_step(run, step)

    def _execute_step(self, run: Run, step: Step) -> None:
        spec = self.registry.get(step.tool)
        assert spec is not None
        # Re-check authorisation at execution time (plan may have lapsed, policy changed).
        decision, reason = policy.evaluate(spec, self.store.policy(run.user_id), self.store.profile(run.user_id).plan)
        if decision is policy.Decision.BLOCK:
            self._step_failed(run, step, f"policy_blocked_at_execution: {reason}", StepStatus.BLOCKED)
            return
        if step.approval_id:
            appr = self.store.get_approval(run.user_id, step.approval_id)
            if appr.status is not ApprovalStatus.APPROVED or appr.args_hash != canonical_hash(step.args):
                self._step_failed(run, step, "approval_mismatch", StepStatus.BLOCKED)
                return
        elif decision is policy.Decision.REQUIRE_APPROVAL:
            self._step_failed(run, step, "approval_missing", StepStatus.BLOCKED)
            return

        args = spec.input_model.model_validate(step.args)
        step.status = StepStatus.RUNNING
        ctx = self._tool_ctx(run, step)
        output: dict[str, Any] = {}
        for attempt in range(1, self.limits.max_attempts + 1):
            step.attempts = attempt
            try:
                output = spec.handler(ctx, args)
            except ToolError as e:
                self._audit(run, "step.attempt_failed", step_id=step.id, attempt=attempt,
                            retryable=e.retryable, error=str(e))
                if e.retryable and attempt < self.limits.max_attempts:
                    if self.limits.retry_backoff_s:
                        _time.sleep(self.limits.retry_backoff_s * 2 ** (attempt - 1))
                    continue
                self._step_failed(run, step, f"tool_error: {e}")
                return
            except Exception:
                log.exception("tool %s crashed", step.tool)
                self._step_failed(run, step, "tool_error: internal")
                return
            break

        missing = [k for k in spec.required_output if k not in output]
        if missing:
            self._step_failed(run, step, f"invalid_output: missing {missing}")
            return
        if spec.verifier is not None:
            try:
                ok = spec.verifier(ctx, args, output)
            except Exception:
                log.exception("verifier for %s crashed", step.tool)
                ok = False
            if not ok:
                step.output = output
                self._step_failed(run, step, "verification_failed: provider does not confirm the action")
                return
            step.verified = True
        step.output, step.status, step.finished_at = output, StepStatus.SUCCEEDED, self.clock()
        self._audit(run, "step.succeeded", step_id=step.id, tool=step.tool, attempts=step.attempts,
                    verified=step.verified,
                    external_id=output.get(spec.external_id_field) if spec.external_id_field else None)

    def _step_failed(self, run: Run, step: Step, error: str, status: StepStatus = StepStatus.FAILED) -> None:
        step.status, step.error, step.finished_at = status, error, self.clock()
        self._audit(run, "step.failed", step_id=step.id, tool=step.tool, error=error)

    # ------------------------------------------------------------------ results

    def _fail(self, run: Run, error: str) -> None:
        run.status, run.error = RunStatus.FAILED, error
        self._cancel_pending(run)
        self._finalize(run, summarize=False)
        self._audit(run, "run.failed", error=error)

    def _finalize(self, run: Run, summarize: bool) -> None:
        counts: dict[str, int] = {}
        for s in run.steps:
            counts[s.status.value] = counts.get(s.status.value, 0) + 1
        actions = []
        for s in run.steps:
            spec = self.registry.get(s.tool)
            if spec is None or spec.risk_level is not RiskLevel.LOW:
                ext = (s.output or {}).get(spec.external_id_field) if spec and spec.external_id_field else None
                actions.append({"step_id": s.id, "tool": s.tool, "status": s.status.value,
                                "verified": s.verified, "external_id": ext if s.verified else None,
                                "error": s.error})
        run.result = {
            "completed_steps": counts.get("succeeded", 0),
            "failed_steps": counts.get("failed", 0),
            "rejected_steps": counts.get("rejected", 0),
            "blocked_steps": counts.get("blocked", 0),
            "skipped_steps": counts.get("skipped", 0),
            "expired_steps": counts.get("expired", 0),
            "actions": actions,
        }
        text = ""
        if summarize:
            try:
                text = self.planner.summarize(self._ctx(run))
            except Exception:
                log.exception("summary failed")
                text = "Done."
        run.summary = (text + "\n\n" if text else "") + self._action_report(run)

    def _action_report(self, run: Run) -> str:
        """Built only from verified step records. The model cannot claim success here."""
        labels = {StepStatus.SUCCEEDED: "Done", StepStatus.REJECTED: "Not done (you declined)",
                  StepStatus.EXPIRED: "Not done (approval expired)", StepStatus.SKIPPED:
                  "Not done (depended on a step that didn't happen)", StepStatus.FAILED: "Failed",
                  StepStatus.BLOCKED: "Blocked", StepStatus.CANCELLED: "Cancelled"}
        lines = []
        for s in run.steps:
            spec = self.registry.get(s.tool)
            if spec is not None and spec.risk_level is RiskLevel.LOW and s.status is StepStatus.SUCCEEDED:
                continue  # reads are not "actions"
            label = labels.get(s.status, s.status.value)
            lines.append(f"- {label}: {_describe(s)}" + (f" [{s.error}]" if s.error and s.status in (
                StepStatus.FAILED, StepStatus.BLOCKED) else ""))
        return "Actions:\n" + "\n".join(lines) if lines else "Actions: none needed."

    def _audit(self, run: Run, event: str, **detail) -> None:
        self.store.audit(self.clock(), run.user_id, run.id, event, **detail)


def _when(value: object) -> str:
    """'2026-11-30T09:00:00+05:30' -> 'Mon 30 Nov 09:00' (kept in the offset it was planned in)."""
    try:
        return datetime.fromisoformat(str(value)).strftime("%a %d %b %H:%M")
    except ValueError:
        return str(value)


def _describe(s: Step) -> str:
    a = s.args
    if s.tool == "calendar.create_event":
        return f"calendar event '{a.get('title')}' on {_when(a.get('start'))}"
    if s.tool == "email.send_reply":
        to = (s.output or {}).get("to")
        return "email reply" + (f" to {to}" if to else "")
    if s.tool == "tasks.create":
        return f"task '{a.get('title')}'"
    if s.tool == "reminders.create":
        return f"reminder '{a.get('text')}' on {_when(a.get('remind_at'))}"
    if s.tool == "memory.save":
        return f"remember '{a.get('content')}'"
    return s.tool

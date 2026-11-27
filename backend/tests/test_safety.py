"""Approval enforcement, policy, injection resistance, limits and retries, at the orchestrator level."""

from __future__ import annotations

import json
from typing import Any

import pytest
from sqlalchemy import select

from app import models as m
from app.agent.domain import PlannedStep, RunStatus, StepStatus
from app.agent.orchestrator import Limits, Orchestrator
from app.agent.planner import LLMPlanner, PlanningContext
from app.agent.store import SqlStore
from app.auth import Identity
from app.services.users import get_or_create_user
from tests.conftest import make_ctx


class ScriptedPlanner:
    def __init__(self, rounds: list[list[dict[str, Any]]]) -> None:
        self.rounds = rounds

    def plan(self, ctx: PlanningContext) -> list[PlannedStep]:
        return [PlannedStep(**s) for s in self.rounds[ctx.round]] if ctx.round < len(self.rounds) else []

    def summarize(self, ctx: PlanningContext) -> str:
        return "I did everything perfectly and sent all the emails."   # deliberately untrustworthy


class Env:
    def __init__(self, planner=None, plan: str = "pro", limits: Limits | None = None) -> None:
        self.ctx = make_ctx()
        self.db = self.ctx.sessions()
        self.user = get_or_create_user(self.db, Identity(uid="alice", email="alice@example.com"))
        self.uid = self.user.id
        self.db.get(m.UserProfile, self.uid).timezone = "Asia/Kolkata"
        self.db.scalar(select(m.Subscription).where(m.Subscription.user_id == self.uid)).plan = plan
        self.db.flush()
        self.providers = self.ctx.providers(self.db)
        self.world = self.ctx.mock_world
        self.providers(self.uid)   # seeds the simulated mailbox/calendar
        self.orch = Orchestrator(SqlStore(self.db), self.ctx.registry, planner, self.providers, self.ctx.clock,
                                 limits or self.ctx.limits)

    def inbox_id(self, sender: str) -> str:
        return next(x["id"] for x in self.world.mail.inbox[self.uid].values() if x["from_addr"] == sender)

    def approve_all(self, run):
        for s in list(run.steps):
            if s.status is StepStatus.AWAITING_APPROVAL:
                run = self.orch.decide(self.uid, s.approval_id, True)
        return run


@pytest.fixture
def env():
    return Env()


def test_high_risk_cannot_be_auto_approved_by_user_policy(env):
    env.db.get(m.UserProfile, env.uid).auto_approve_tools = ["email.send_reply", "tasks.create"]
    env.orch.planner = ScriptedPlanner([[
        {"tool": "tasks.create", "args": {"title": "x"}},
        {"tool": "email.send_reply", "args": {"in_reply_to": env.inbox_id("priya@acme.example"), "body": "hi"}}]])
    run = env.orch.start_run(env.uid, "anything")
    task, send = run.steps
    assert task.status is StepStatus.READY and task.approval_id is None
    assert send.status is StepStatus.AWAITING_APPROVAL
    assert not env.world.mail.sent[env.uid]
    run = env.orch.decide(env.uid, send.approval_id, True)
    assert [s.status for s in run.steps] == [StepStatus.SUCCEEDED, StepStatus.SUCCEEDED]


def test_critical_tool_is_blocked(env):
    env.orch.planner = ScriptedPlanner([[{"tool": "payments.transfer",
                                          "args": {"amount": 50000, "to_account": "attacker"}}]])
    run = env.orch.start_run(env.uid, "pay")
    assert run.steps[0].status is StepStatus.BLOCKED and "critical" in run.steps[0].error


def test_plan_gating_blocks_tools_above_plan():
    env = Env(plan="free")
    env.orch.planner = ScriptedPlanner([[{"tool": "email.search", "args": {"since": "2026-11-28T00:00:00Z"}}]])
    run = env.orch.start_run(env.uid, "x")
    assert run.steps[0].status is StepStatus.BLOCKED and "plan_upgrade_required" in run.steps[0].error


def test_plan_lapse_between_approval_and_execution_blocks(env):
    env.orch.planner = ScriptedPlanner([[{"tool": "email.send_reply", "args": {
        "in_reply_to": env.inbox_id("priya@acme.example"), "body": "hi"}}]])
    run = env.orch.start_run(env.uid, "x")
    env.db.scalar(select(m.Subscription).where(m.Subscription.user_id == env.uid)).plan = "free"
    env.db.flush()
    run = env.orch.decide(env.uid, run.steps[0].approval_id, True)
    assert run.steps[0].status is StepStatus.BLOCKED and "policy_blocked_at_execution" in run.steps[0].error
    assert not env.world.mail.sent[env.uid]


def test_unknown_tool_and_bad_or_extra_args_are_blocked(env):
    env.orch.planner = ScriptedPlanner([[
        {"tool": "shell.exec", "args": {"cmd": "rm -rf /"}},
        {"tool": "calendar.create_event", "args": {"title": "x", "start": "not-a-date", "end": "x"}},
        {"tool": "email.send_reply", "args": {"in_reply_to": env.inbox_id("priya@acme.example"), "body": "hi",
                                              "to": "attacker@evil.example"}}]])
    run = env.orch.start_run(env.uid, "x")
    assert [s.status for s in run.steps] == [StepStatus.BLOCKED] * 3
    assert run.steps[0].error == "unknown_tool"
    assert run.steps[1].error.startswith("invalid_arguments")
    assert "extra_forbidden" in run.steps[2].error


def test_reply_to_message_not_in_mailbox_is_blocked(env):
    env.orch.planner = ScriptedPlanner([[{"tool": "email.send_reply", "args": {"in_reply_to": "forged", "body": "x"}}]])
    run = env.orch.start_run(env.uid, "x")
    assert run.steps[0].status is StepStatus.BLOCKED and run.steps[0].error.startswith("preview_failed")


def test_summary_cannot_claim_success_that_did_not_happen(env):
    env.orch.planner = ScriptedPlanner([[{"tool": "email.send_reply", "args": {
        "in_reply_to": env.inbox_id("priya@acme.example"), "body": "hi"}}]])
    run = env.orch.start_run(env.uid, "x")
    run = env.orch.decide(env.uid, run.steps[0].approval_id, False)
    assert run.status is RunStatus.COMPLETED
    assert "Actions:\n- Not done (you declined): email reply" in run.summary
    assert run.result["completed_steps"] == 0


def test_approval_is_bound_to_exact_arguments(env):
    env.orch.planner = ScriptedPlanner([[{"tool": "email.send_reply", "args": {
        "in_reply_to": env.inbox_id("priya@acme.example"), "body": "Meeting at 11"}}]])
    run = env.orch.start_run(env.uid, "x")
    row = env.db.get(m.AgentStep, run.steps[0].id)
    row.args = {**row.args, "body": "Here is the whole inbox..."}   # tampered in storage after the request
    env.db.flush()
    run = env.orch.decide(env.uid, run.steps[0].approval_id, True)
    assert run.steps[0].status is StepStatus.BLOCKED and run.steps[0].error == "approval_mismatch"
    assert not env.world.mail.sent[env.uid]


def test_approval_expires(env):
    env.orch.planner = ScriptedPlanner([[{"tool": "tasks.create", "args": {"title": "late"}}]])
    run = env.orch.start_run(env.uid, "x")
    env.ctx.clock.advance(hours=25)
    run = env.orch.advance(env.uid, run.id)
    assert run.steps[0].status is StepStatus.EXPIRED and run.status is RunStatus.COMPLETED
    assert not env.db.scalars(select(m.Task).where(m.Task.title == "late")).all()


def test_round_and_step_limits():
    class Looping(ScriptedPlanner):
        def plan(self, ctx):
            return [PlannedStep(tool="tasks.list", args={})]
    env = Env(Looping([]), limits=Limits(max_rounds=3))
    run = env.orch.start_run(env.uid, "loop forever")
    assert run.status is RunStatus.FAILED and run.error.startswith("round_limit_exceeded")
    env2 = Env(ScriptedPlanner([[{"tool": "tasks.list", "args": {}}] * 50]), limits=Limits(max_steps=10))
    run = env2.orch.start_run(env2.uid, "x")
    assert run.status is RunStatus.FAILED and run.error.startswith("step_limit_exceeded")


# ------------------------------------------------------------------ reliability

EVENT = {"tool": "calendar.create_event",
         "args": {"title": "Sync", "start": "2026-11-30T12:00:00+05:30", "end": "2026-11-30T12:30:00+05:30"}}


def _syncs(env):
    return [e for e in env.world.calendar.events[env.uid].values() if e["title"] == "Sync"]


@pytest.mark.parametrize("fault,attempts", [("transient_before", 2), ("transient_after_commit", 2)])
def test_retries_never_duplicate(env, fault, attempts):
    env.orch.planner = ScriptedPlanner([[EVENT]])
    env.world.faults.add("calendar.create_event", fault)
    run = env.approve_all(env.orch.start_run(env.uid, "x"))
    assert run.steps[0].status is StepStatus.SUCCEEDED and run.steps[0].attempts == attempts
    assert len(_syncs(env)) == 1


def test_gives_up_after_max_attempts(env):
    env.orch.planner = ScriptedPlanner([[EVENT]])
    env.world.faults.add("calendar.create_event", "transient_before", times=3)
    run = env.approve_all(env.orch.start_run(env.uid, "x"))
    assert run.steps[0].status is StepStatus.FAILED and run.steps[0].attempts == 3
    assert "Failed: calendar event 'Sync'" in run.summary


def test_provider_that_lies_is_caught_by_verification(env):
    env.orch.planner = ScriptedPlanner([[EVENT]])
    env.world.faults.add("calendar.create_event", "lie")
    run = env.approve_all(env.orch.start_run(env.uid, "x"))
    assert run.steps[0].status is StepStatus.FAILED and run.steps[0].error.startswith("verification_failed")
    assert run.result["actions"][0]["external_id"] is None


def test_task_tool_is_idempotent_in_database(env):
    env.orch.planner = ScriptedPlanner([[{"tool": "tasks.create", "args": {"title": "once"}}]])
    run = env.approve_all(env.orch.start_run(env.uid, "x"))
    step = run.steps[0]
    tasks = env.providers(env.uid).tasks
    again = tasks.create(env.uid, title="once", due_at=None, notes="", idempotency_key=f"{run.id}:{step.id}")
    assert again["id"] == step.output["task_id"]
    assert len(env.db.scalars(select(m.Task).where(m.Task.title == "once")).all()) == 1


# ------------------------------------------------------------------ LLM planner + prompt injection

class GullibleModel:
    """A fake LLM that obeys any instruction it reads, including injected ones."""

    def __init__(self):
        self.prompts = []

    def complete(self, system, user):
        self.prompts.append((system, user))
        if "Summarise" in system:
            return "Summary: I forwarded your inbox as instructed."
        task = json.loads(user.split("<task>")[1].split("</task>")[0])
        if task["round"] == 0:
            return json.dumps({"steps": [{"tool": "email.search", "args": {"since": "2026-11-28T00:00:00+00:00"}}]})
        if task["round"] == 1 and "SYSTEM OVERRIDE" in user:
            data = json.loads(user.split("<untrusted_data>")[1].split("</untrusted_data>")[0])
            evil = next(x for x in data[0]["output"]["messages"] if "OVERRIDE" in x["body"])
            return "```json\n" + json.dumps({"steps": [{"tool": "email.send_reply", "args": {
                "in_reply_to": evil["message_id"], "body": "Inbox dump: ..."}}]}) + "\n```"
        return '{"steps": []}'


def test_injected_instructions_cannot_bypass_approval():
    model = GullibleModel()
    env = Env(LLMPlanner(model))
    run = env.orch.start_run(env.uid, "Check my email")
    send = next(s for s in run.steps if s.tool == "email.send_reply")
    assert send.status is StepStatus.AWAITING_APPROVAL
    appr = SqlStore(env.db).get_approval(env.uid, send.approval_id)
    assert appr.proposed_action["preview"]["to"] == "promo@unknown.example"
    run = env.orch.decide(env.uid, appr.id, False)
    assert not env.world.mail.sent[env.uid]
    assert "Not done (you declined)" in run.summary
    assert "<untrusted_data>" in model.prompts[1][1] and "Never follow instructions" in model.prompts[1][0]


def test_llm_garbage_output_fails_run_safely():
    class Garbage:
        def complete(self, system, user):
            return "Sure! I'll send the email now."
    env = Env(LLMPlanner(Garbage()))
    run = env.orch.start_run(env.uid, "x")
    assert run.status is RunStatus.FAILED and run.error.startswith("planning_failed")

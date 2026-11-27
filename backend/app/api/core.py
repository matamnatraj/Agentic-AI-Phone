"""Profile, conversations, chat, agent runs, approvals, tasks, reminders, memory, devices, audit."""

from __future__ import annotations

from typing import Literal
from zoneinfo import available_timezones

from fastapi import APIRouter, Query
from pydantic import AwareDatetime, BaseModel, Field, field_validator
from sqlalchemy import delete, select

from app import models as m
from app.agent.domain import ApprovalStatus, Run
from app.agent.store import SqlStore
from app.api.deps import DB, Ctx, CurrentUser, IdempotencyKey
from app.errors import AppError, NotFound
from app.ids import valid_id
from app.plans import PLANS, get_plan
from app.services import chat, usage

router = APIRouter(prefix="/v1")
LANG_PATTERN = r"^[a-z]{2}(-[A-Z]{2})?$"


# ------------------------------------------------------------------ profile

class ProfileOut(BaseModel):
    id: str
    email: str | None
    display_name: str
    language: str
    locale: str
    timezone: str
    memory_enabled: bool
    auto_approve_tools: list[str]
    plan: str


class ProfilePatch(BaseModel):
    display_name: str | None = Field(None, max_length=120)
    language: str | None = Field(None, pattern=LANG_PATTERN)
    locale: str | None = Field(None, max_length=20)
    timezone: str | None = None
    memory_enabled: bool | None = None
    auto_approve_tools: list[Literal["calendar.create_event", "tasks.create", "reminders.create"]] | None = None

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str | None) -> str | None:
        if v is not None and v not in available_timezones():
            raise ValueError("unknown timezone")
        return v


def _profile(db, user: m.User) -> ProfileOut:
    p = db.get(m.UserProfile, user.id)
    return ProfileOut(id=user.id, email=user.email, display_name=p.display_name, language=p.language,
                      locale=p.locale, timezone=p.timezone, memory_enabled=p.memory_enabled,
                      auto_approve_tools=p.auto_approve_tools, plan=usage.current_plan(db, user.id))


@router.get("/users/me", response_model=ProfileOut)
def me(user: CurrentUser, db: DB):
    return _profile(db, user)


@router.patch("/users/me", response_model=ProfileOut)
def update_me(body: ProfilePatch, user: CurrentUser, db: DB):
    p = db.get(m.UserProfile, user.id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(p, field, value)
    db.flush()
    return _profile(db, user)


@router.get("/usage")
def get_usage(user: CurrentUser, db: DB, ctx: Ctx):
    return usage.usage_summary(db, user.id, ctx.clock())


# ------------------------------------------------------------------ conversations & chat

class ChatIn(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None
    language: str | None = Field(None, pattern=LANG_PATTERN)


@router.post("/chat/messages", status_code=201)
def send_message(body: ChatIn, user: CurrentUser, db: DB, ctx: Ctx, key: IdempotencyKey):
    return chat.send_message(ctx, db, user, content=body.content, language=body.language,
                             conversation_id=body.conversation_id, idempotency_key=key)


@router.get("/conversations")
def list_conversations(user: CurrentUser, db: DB, limit: int = Query(30, ge=1, le=100)):
    rows = db.scalars(select(m.Conversation).where(m.Conversation.user_id == user.id)
                      .order_by(m.Conversation.updated_at.desc()).limit(limit))
    return [{"id": c.id, "title": c.title, "updated_at": c.updated_at.isoformat()} for c in rows]


@router.post("/conversations", status_code=201)
def create_conversation(user: CurrentUser, db: DB):
    conv = m.Conversation(user_id=user.id)
    db.add(conv)
    db.flush()
    return {"id": conv.id, "title": conv.title, "updated_at": conv.updated_at.isoformat()}


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str, user: CurrentUser, db: DB):
    conv = chat.get_conversation(db, user.id, conversation_id)
    msgs = db.scalars(select(m.Message).where(m.Message.conversation_id == conv.id).order_by(m.Message.created_at))
    return {"id": conv.id, "title": conv.title, "messages": [chat.message_view(x) for x in msgs]}


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, user: CurrentUser, db: DB):
    db.delete(chat.get_conversation(db, user.id, conversation_id))


@router.delete("/conversations", status_code=204)
def clear_history(user: CurrentUser, db: DB):
    db.execute(delete(m.Conversation).where(m.Conversation.user_id == user.id))


# ------------------------------------------------------------------ agent runs & approvals

class StartRunIn(BaseModel):
    goal: str = Field(min_length=1, max_length=2000)
    language: str = Field("en", pattern=LANG_PATTERN)
    conversation_id: str | None = None


def run_view(db, run: Run) -> dict:
    pending = [a.model_dump(mode="json") for a in SqlStore(db).list_approvals(run.user_id, ApprovalStatus.PENDING,
                                                                               run_id=run.id)]
    return {"run_id": run.id, "status": run.status.value, "goal": run.goal, "conversation_id": run.conversation_id,
            "rounds": run.planned_rounds, "pending_approvals": pending,
            "steps": [s.model_dump(mode="json", exclude={"run_id"}) for s in run.steps],
            "summary": run.summary, "result": run.result, "error": run.error,
            "created_at": run.created_at.isoformat(), "updated_at": run.updated_at.isoformat()}


@router.post("/agents/runs", status_code=201)
def start_run(body: StartRunIn, user: CurrentUser, db: DB, ctx: Ctx, key: IdempotencyKey):
    existing = db.get(m.IdempotencyKey, (user.id, key))
    if existing is None:
        usage.enforce_and_record(db, user.id, "agent_run", ctx.clock())
    if body.conversation_id:
        chat.get_conversation(db, user.id, body.conversation_id)
    run = ctx.orchestrator(db, user.id).start_run(user.id, body.goal, body.language, key, body.conversation_id)
    return run_view(db, run)


@router.get("/agents/runs")
def list_runs(user: CurrentUser, db: DB, limit: int = Query(20, ge=1, le=100)):
    return [{"run_id": r.id, "goal": r.goal, "status": r.status, "created_at": r.created_at.isoformat(),
             "result": r.result} for r in SqlStore(db).list_runs(user.id, limit)]


@router.get("/agents/runs/{run_id}")
def get_run(run_id: str, user: CurrentUser, db: DB, ctx: Ctx):
    run = ctx.orchestrator(db, user.id).advance(user.id, run_id)   # also expires stale approvals
    return run_view(db, run)


@router.post("/agents/runs/{run_id}/cancel")
def cancel_run(run_id: str, user: CurrentUser, db: DB, ctx: Ctx):
    run = ctx.orchestrator(db, user.id).cancel(user.id, run_id)
    chat.post_run_update(db, run, ctx.clock())
    return run_view(db, run)


@router.get("/approvals")
def list_approvals(user: CurrentUser, db: DB, status: ApprovalStatus | None = ApprovalStatus.PENDING):
    return [a.model_dump(mode="json") for a in SqlStore(db).list_approvals(user.id, status)]


def _decide(approval_id: str, approve: bool, user: m.User, db, ctx) -> dict:
    run = ctx.orchestrator(db, user.id).decide(user.id, approval_id, approve)
    chat.post_run_update(db, run, ctx.clock())
    return run_view(db, run)


@router.post("/approvals/{approval_id}/approve")
def approve(approval_id: str, user: CurrentUser, db: DB, ctx: Ctx):
    return _decide(approval_id, True, user, db, ctx)


@router.post("/approvals/{approval_id}/reject")
def reject(approval_id: str, user: CurrentUser, db: DB, ctx: Ctx):
    return _decide(approval_id, False, user, db, ctx)


@router.get("/tools")
def tools(user: CurrentUser, ctx: Ctx):
    return ctx.registry.describe_all()


@router.get("/audit")
def audit(user: CurrentUser, db: DB, run_id: str | None = None):
    store = SqlStore(db)
    return {"chain_valid": store.verify_audit_chain(user.id),
            "entries": [e.model_dump(mode="json") for e in store.audit_for(user.id, run_id)]}


# ------------------------------------------------------------------ tasks

class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    notes: str = Field("", max_length=2000)
    due_at: AwareDatetime | None = None


class TaskPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    notes: str | None = Field(None, max_length=2000)
    due_at: AwareDatetime | None = None
    status: Literal["open", "done"] | None = None


def task_view(t: m.Task) -> dict:
    return {"id": t.id, "title": t.title, "notes": t.notes, "due_at": t.due_at.isoformat() if t.due_at else None,
            "status": t.status, "source": t.source, "created_at": t.created_at.isoformat()}


def _task(db, user_id: str, task_id: str) -> m.Task:
    t = db.get(m.Task, task_id) if valid_id(task_id) else None
    if t is None or t.user_id != user_id:
        raise NotFound("task not found")
    return t


@router.get("/tasks")
def list_tasks(user: CurrentUser, db: DB, status: Literal["open", "done", "all"] = "open"):
    q = select(m.Task).where(m.Task.user_id == user.id)
    if status != "all":
        q = q.where(m.Task.status == status)
    return [task_view(t) for t in db.scalars(q.order_by(m.Task.due_at.is_(None), m.Task.due_at, m.Task.created_at))]


@router.post("/tasks", status_code=201)
def create_task(body: TaskIn, user: CurrentUser, db: DB, key: IdempotencyKey):
    existing = db.scalar(select(m.Task).where(m.Task.user_id == user.id, m.Task.external_key == f"api:{key}"))
    if existing:
        return task_view(existing)
    t = m.Task(user_id=user.id, external_key=f"api:{key}", **body.model_dump())
    db.add(t)
    db.flush()
    return task_view(t)


@router.patch("/tasks/{task_id}")
def update_task(task_id: str, body: TaskPatch, user: CurrentUser, db: DB):
    t = _task(db, user.id, task_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(t, field, value)
    db.flush()
    return task_view(t)


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: str, user: CurrentUser, db: DB):
    db.delete(_task(db, user.id, task_id))


# ------------------------------------------------------------------ reminders

class ReminderIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    scheduled_at: AwareDatetime
    task_id: str | None = None


def reminder_view(r: m.Reminder) -> dict:
    return {"id": r.id, "text": r.text, "scheduled_at": r.scheduled_at.isoformat(), "status": r.status,
            "task_id": r.task_id, "sent_at": r.sent_at.isoformat() if r.sent_at else None}


@router.get("/reminders")
def list_reminders(user: CurrentUser, db: DB):
    q = select(m.Reminder).where(m.Reminder.user_id == user.id, m.Reminder.status == "scheduled")
    return [reminder_view(r) for r in db.scalars(q.order_by(m.Reminder.scheduled_at))]


@router.post("/reminders", status_code=201)
def create_reminder(body: ReminderIn, user: CurrentUser, db: DB, ctx: Ctx, key: IdempotencyKey):
    if body.scheduled_at <= ctx.clock():
        raise AppError("reminder time must be in the future")
    if body.task_id:
        _task(db, user.id, body.task_id)
    existing = db.scalar(select(m.Reminder).where(m.Reminder.user_id == user.id,
                                                  m.Reminder.external_key == f"api:{key}"))
    if existing:
        return reminder_view(existing)
    r = m.Reminder(user_id=user.id, external_key=f"api:{key}", **body.model_dump())
    db.add(r)
    db.flush()
    return reminder_view(r)


@router.delete("/reminders/{reminder_id}", status_code=204)
def cancel_reminder(reminder_id: str, user: CurrentUser, db: DB):
    r = db.get(m.Reminder, reminder_id) if valid_id(reminder_id) else None
    if r is None or r.user_id != user.id:
        raise NotFound("reminder not found")
    r.status = "cancelled"


# ------------------------------------------------------------------ memory

class MemoryIn(BaseModel):
    content: str = Field(min_length=1, max_length=500)
    memory_type: Literal["profile", "preference", "task"] = "preference"
    key: Literal["meeting_window_start", "meeting_window_end", "preferred_language", "work_days",
                 "home_city"] | None = None


class MemoryPatch(BaseModel):
    content: str = Field(min_length=1, max_length=500)


def memory_view(i: m.MemoryItem) -> dict:
    return {"id": i.id, "memory_type": i.memory_type, "key": i.key, "content": i.content, "source": i.source,
            "created_at": i.created_at.isoformat(), "updated_at": i.updated_at.isoformat()}


def _memory(db, user_id: str, memory_id: str) -> m.MemoryItem:
    i = db.get(m.MemoryItem, memory_id) if valid_id(memory_id) else None
    if i is None or i.user_id != user_id:
        raise NotFound("memory item not found")
    return i


@router.get("/memory")
def list_memory(user: CurrentUser, db: DB):
    q = select(m.MemoryItem).where(m.MemoryItem.user_id == user.id).order_by(m.MemoryItem.updated_at.desc())
    p = db.get(m.UserProfile, user.id)
    return {"enabled": p.memory_enabled, "items": [memory_view(i) for i in db.scalars(q)]}


@router.post("/memory", status_code=201)
def add_memory(body: MemoryIn, user: CurrentUser, db: DB):
    limit = get_plan(usage.current_plan(db, user.id)).memory_items_max
    if len(db.scalars(select(m.MemoryItem.id).where(m.MemoryItem.user_id == user.id)).all()) >= limit:
        raise AppError("memory limit for your plan reached")
    item = db.scalar(select(m.MemoryItem).where(m.MemoryItem.user_id == user.id, m.MemoryItem.key == body.key)) \
        if body.key else None
    if item is None:
        item = m.MemoryItem(user_id=user.id, source="user_confirmed", **body.model_dump())
        db.add(item)
    else:
        item.content, item.source = body.content, "user_confirmed"
    db.flush()
    return memory_view(item)


@router.patch("/memory/{memory_id}")
def edit_memory(memory_id: str, body: MemoryPatch, user: CurrentUser, db: DB):
    i = _memory(db, user.id, memory_id)
    i.content, i.source = body.content, "user_confirmed"
    db.flush()
    return memory_view(i)


@router.delete("/memory/{memory_id}", status_code=204)
def delete_memory(memory_id: str, user: CurrentUser, db: DB):
    db.delete(_memory(db, user.id, memory_id))


@router.delete("/memory", status_code=204)
def clear_memory(user: CurrentUser, db: DB):
    db.execute(delete(m.MemoryItem).where(m.MemoryItem.user_id == user.id))


# ------------------------------------------------------------------ devices

class DeviceIn(BaseModel):
    platform: Literal["android", "ios"]
    push_token: str | None = Field(None, max_length=4096)
    app_version: str | None = Field(None, max_length=40)


@router.post("/devices", status_code=201)
def register_device(body: DeviceIn, user: CurrentUser, db: DB, ctx: Ctx):
    d = db.scalar(select(m.Device).where(m.Device.user_id == user.id, m.Device.push_token == body.push_token)) \
        if body.push_token else None
    if d is None:
        d = m.Device(user_id=user.id, **body.model_dump())
        db.add(d)
    d.last_seen_at, d.revoked_at, d.app_version = ctx.clock(), None, body.app_version
    db.flush()
    return {"id": d.id, "platform": d.platform}


@router.get("/devices")
def list_devices(user: CurrentUser, db: DB):
    q = select(m.Device).where(m.Device.user_id == user.id, m.Device.revoked_at.is_(None))
    return [{"id": d.id, "platform": d.platform, "app_version": d.app_version,
             "last_seen_at": d.last_seen_at.isoformat()} for d in db.scalars(q)]


@router.delete("/devices/{device_id}", status_code=204)
def revoke_device(device_id: str, user: CurrentUser, db: DB, ctx: Ctx):
    d = db.get(m.Device, device_id) if valid_id(device_id) else None
    if d is None or d.user_id != user.id:
        raise NotFound("device not found")
    d.revoked_at, d.push_token = ctx.clock(), None


# ------------------------------------------------------------------ plans (public)

@router.get("/plans")
def plans():
    return [{"id": p.id, "name": p.name, "price_inr_month": p.price_inr_month,
             "chat_messages_per_month": p.chat_messages_per_month, "agent_runs_per_month": p.agent_runs_per_month,
             "memory_items_max": p.memory_items_max, "features": sorted(p.features)} for p in PLANS.values()]


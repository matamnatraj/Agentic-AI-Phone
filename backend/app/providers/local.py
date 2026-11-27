"""The app's own data, used as agent tool backends: tasks, reminders, memory."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models as m
from app.agent.tools.base import ToolError
from app.ids import valid_id
from app.plans import get_plan


def task_dict(t: m.Task) -> dict:
    return {"id": t.id, "title": t.title, "notes": t.notes, "due_at": t.due_at, "status": t.status}


class TaskStore:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self, user_id: str, *, due_before: datetime | None, status: str) -> list[dict]:
        q = select(m.Task).where(m.Task.user_id == user_id)
        if status != "all":
            q = q.where(m.Task.status == status)
        if due_before is not None:
            q = q.where(m.Task.due_at.is_not(None), m.Task.due_at < due_before)
        rows = self.db.scalars(q.order_by(m.Task.due_at.is_(None), m.Task.due_at)).all()
        return [task_dict(t) for t in rows]

    def create(self, user_id: str, *, title: str, due_at: datetime | None, notes: str, idempotency_key: str) -> dict:
        existing = self.db.scalar(select(m.Task).where(m.Task.user_id == user_id,
                                                       m.Task.external_key == idempotency_key))
        if existing:
            return task_dict(existing)
        t = m.Task(user_id=user_id, title=title, due_at=due_at, notes=notes, source="agent",
                   external_key=idempotency_key)
        self.db.add(t)
        self.db.flush()
        return task_dict(t)

    def get(self, user_id: str, task_id: str) -> dict | None:
        t = self.db.get(m.Task, task_id) if valid_id(task_id) else None
        return task_dict(t) if t and t.user_id == user_id else None


class ReminderStore:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, user_id: str, *, text: str, remind_at: datetime, idempotency_key: str) -> dict:
        existing = self.db.scalar(select(m.Reminder).where(m.Reminder.user_id == user_id,
                                                           m.Reminder.external_key == idempotency_key))
        r = existing or m.Reminder(user_id=user_id, text=text, scheduled_at=remind_at, external_key=idempotency_key)
        if not existing:
            self.db.add(r)
            self.db.flush()
        return {"id": r.id, "text": r.text, "scheduled_at": r.scheduled_at}

    def get(self, user_id: str, reminder_id: str) -> dict | None:
        r = self.db.get(m.Reminder, reminder_id) if valid_id(reminder_id) else None
        return {"id": r.id, "text": r.text, "scheduled_at": r.scheduled_at} if r and r.user_id == user_id else None


class MemoryStore:
    def __init__(self, db: Session) -> None:
        self.db = db

    def save(self, user_id: str, *, content: str, memory_type: str, key: str | None, plan: str) -> dict:
        profile = self.db.get(m.UserProfile, user_id)
        if profile is not None and not profile.memory_enabled:
            raise ToolError("memory is turned off for this user")
        count = len(self.db.scalars(select(m.MemoryItem.id).where(m.MemoryItem.user_id == user_id)).all())
        if count >= get_plan(plan).memory_items_max:
            raise ToolError("memory limit for this plan reached")
        item = None
        if key:
            item = self.db.scalar(select(m.MemoryItem).where(m.MemoryItem.user_id == user_id,
                                                             m.MemoryItem.key == key))
        if item is None:
            item = m.MemoryItem(user_id=user_id, memory_type=memory_type, key=key, content=content,
                                source="agent_approved")
            self.db.add(item)
        else:
            item.content, item.memory_type, item.source = content, memory_type, "agent_approved"
        self.db.flush()
        return {"id": item.id, "content": item.content, "key": item.key}

    def get(self, user_id: str, memory_id: str) -> dict | None:
        i = self.db.get(m.MemoryItem, memory_id) if valid_id(memory_id) else None
        return {"id": i.id, "content": i.content, "key": i.key} if i and i.user_id == user_id else None

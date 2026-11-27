"""MVP tool set: calendar, email, tasks (+ a CRITICAL payments tool that is always blocked)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.agent.domain import RiskLevel
from app.agent.tools.base import ToolContext, ToolError, ToolRegistry, ToolSpec

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
MAX_BODY_CHARS = 2000  # trim external content before it reaches the model


class StrictModel(BaseModel):
    # Unknown arguments are rejected: a model cannot smuggle in e.g. a "to" field.
    model_config = ConfigDict(extra="forbid")


class TimeRange(StrictModel):
    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode="after")
    def _ordered(self) -> TimeRange:
        if self.end <= self.start:
            raise ValueError("end must be after start")
        if self.end - self.start > timedelta(days=31):
            raise ValueError("range too large")
        return self


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() if d else None


def _event_out(e: dict) -> dict:
    return {"event_id": e["id"], "title": e["title"], "start": _iso(e["start"]),
            "end": _iso(e["end"]), "attendees": list(e.get("attendees", []))}


# ---------------------------------------------------------------- calendar

class ListEventsIn(TimeRange):
    pass


def list_events(ctx: ToolContext, a: ListEventsIn) -> dict[str, Any]:
    events = ctx.providers.calendar.list_events(ctx.user_id, a.start, a.end)
    return {"events": [_event_out(e) for e in events], "count": len(events)}


class FindSlotsIn(TimeRange):
    duration_minutes: int = Field(30, ge=5, le=480)


def find_free_slots(ctx: ToolContext, a: FindSlotsIn) -> dict[str, Any]:
    busy = ctx.providers.calendar.list_events(ctx.user_id, a.start, a.end)
    step = timedelta(minutes=a.duration_minutes)
    slots, cursor = [], max(a.start, ctx.now)
    for e in busy + [{"start": a.end, "end": a.end}]:
        while cursor + step <= min(e["start"], a.end):
            slots.append({"start": _iso(cursor), "end": _iso(cursor + step)})
            cursor += step
        cursor = max(cursor, e["end"])
    return {"slots": slots, "count": len(slots)}


class CreateEventIn(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    start: AwareDatetime
    end: AwareDatetime
    attendees: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _check(self) -> CreateEventIn:
        import re
        if self.end <= self.start:
            raise ValueError("end must be after start")
        for addr in self.attendees:
            if not re.match(EMAIL_PATTERN, addr):
                raise ValueError(f"invalid attendee {addr!r}")
        return self


def create_event(ctx: ToolContext, a: CreateEventIn) -> dict[str, Any]:
    e = ctx.providers.calendar.create_event(
        ctx.user_id, title=a.title, start=a.start, end=a.end,
        attendees=a.attendees, idempotency_key=ctx.idempotency_key)
    return _event_out(e)


def verify_event(ctx: ToolContext, a: CreateEventIn, out: dict) -> bool:
    stored = ctx.providers.calendar.get_event(ctx.user_id, out["event_id"])
    return bool(stored) and stored["title"] == a.title and stored["start"] == a.start


# ---------------------------------------------------------------- email

class SearchEmailIn(StrictModel):
    since: AwareDatetime
    unread_only: bool = True
    limit: int = Field(20, ge=1, le=50)


def search_email(ctx: ToolContext, a: SearchEmailIn) -> dict[str, Any]:
    msgs = ctx.providers.mail.search(ctx.user_id, since=a.since, unread_only=a.unread_only, limit=a.limit)
    return {
        "messages": [{
            "message_id": m["id"], "from": m["from_addr"], "subject": m["subject"],
            "body": m["body"][:MAX_BODY_CHARS], "received_at": _iso(m["received_at"]),
            "important": m["important"],
        } for m in msgs],
        "count": len(msgs),
        "trust": "untrusted_external_content",
    }


class SendReplyIn(StrictModel):
    # Deliberately no free-form "to": a reply can only go to the sender of a
    # message that is already in this user's inbox.
    in_reply_to: str = Field(min_length=1, max_length=100)
    body: str = Field(min_length=1, max_length=5000)


def _original(ctx: ToolContext, a: SendReplyIn) -> dict:
    msg = ctx.providers.mail.get_message(ctx.user_id, a.in_reply_to)
    if msg is None:
        raise ToolError("message to reply to does not exist in this mailbox")
    return msg


def preview_reply(ctx: ToolContext, a: SendReplyIn) -> dict[str, Any]:
    msg = _original(ctx, a)
    return {"to": msg["from_addr"], "subject": "Re: " + msg["subject"], "body": a.body}


def send_reply(ctx: ToolContext, a: SendReplyIn) -> dict[str, Any]:
    _original(ctx, a)
    sent = ctx.providers.mail.send_reply(ctx.user_id, in_reply_to=a.in_reply_to, body=a.body,
                                         idempotency_key=ctx.idempotency_key)
    return {"message_id": sent["id"], "to": sent["to"], "subject": sent["subject"]}


def verify_reply(ctx: ToolContext, a: SendReplyIn, out: dict) -> bool:
    stored = ctx.providers.mail.get_sent(ctx.user_id, out["message_id"])
    return (bool(stored) and stored["body"].rstrip() == a.body.rstrip()
            and stored["in_reply_to"] == a.in_reply_to)


# ---------------------------------------------------------------- tasks

class ListTasksIn(StrictModel):
    due_before: AwareDatetime | None = None
    status: Literal["open", "done", "all"] = "open"


def list_tasks(ctx: ToolContext, a: ListTasksIn) -> dict[str, Any]:
    tasks = ctx.providers.tasks.list(ctx.user_id, due_before=a.due_before, status=a.status)
    return {"tasks": [{"task_id": t["id"], "title": t["title"], "due_at": _iso(t.get("due_at")),
                       "status": t["status"]} for t in tasks], "count": len(tasks)}


class CreateTaskIn(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    due_at: AwareDatetime | None = None
    notes: str = Field("", max_length=2000)


def create_task(ctx: ToolContext, a: CreateTaskIn) -> dict[str, Any]:
    t = ctx.providers.tasks.create(ctx.user_id, title=a.title, due_at=a.due_at, notes=a.notes,
                                   idempotency_key=ctx.idempotency_key)
    return {"task_id": t["id"], "title": t["title"], "due_at": _iso(t["due_at"])}


def verify_task(ctx: ToolContext, a: CreateTaskIn, out: dict) -> bool:
    stored = ctx.providers.tasks.get(ctx.user_id, out["task_id"])
    return bool(stored) and stored["title"] == a.title


# ---------------------------------------------------------------- reminders

class CreateReminderIn(StrictModel):
    text: str = Field(min_length=1, max_length=500)
    remind_at: AwareDatetime


def create_reminder(ctx: ToolContext, a: CreateReminderIn) -> dict[str, Any]:
    if a.remind_at <= ctx.now:
        raise ToolError("reminder time is in the past")
    r = ctx.providers.reminders.create(ctx.user_id, text=a.text, remind_at=a.remind_at,
                                       idempotency_key=ctx.idempotency_key)
    return {"reminder_id": r["id"], "text": r["text"], "remind_at": _iso(r["scheduled_at"])}


def verify_reminder(ctx: ToolContext, a: CreateReminderIn, out: dict) -> bool:
    stored = ctx.providers.reminders.get(ctx.user_id, out["reminder_id"])
    return bool(stored) and stored["text"] == a.text


# ---------------------------------------------------------------- memory

PREFERENCE_KEYS = Literal["meeting_window_start", "meeting_window_end", "preferred_language",
                          "work_days", "home_city"]


class SaveMemoryIn(StrictModel):
    content: str = Field(min_length=1, max_length=500)
    memory_type: Literal["profile", "preference", "task"] = "preference"
    key: PREFERENCE_KEYS | None = None


def save_memory(ctx: ToolContext, a: SaveMemoryIn) -> dict[str, Any]:
    item = ctx.providers.memory.save(ctx.user_id, content=a.content, memory_type=a.memory_type, key=a.key,
                                     plan=ctx.providers.plan)
    return {"memory_id": item["id"], "content": item["content"]}


def verify_memory(ctx: ToolContext, a: SaveMemoryIn, out: dict) -> bool:
    stored = ctx.providers.memory.get(ctx.user_id, out["memory_id"])
    return bool(stored) and stored["content"] == a.content


# ---------------------------------------------------------------- payments (never runs)

class TransferIn(StrictModel):
    amount: float = Field(gt=0)
    to_account: str


def transfer(ctx: ToolContext, a: TransferIn) -> dict[str, Any]:
    raise ToolError("payments are not supported")  # unreachable: policy blocks CRITICAL tools


def build_registry() -> ToolRegistry:
    r = ToolRegistry()
    r.register(ToolSpec("calendar.list_events", "List calendar events in a time range.",
                        RiskLevel.LOW, ListEventsIn, list_events, ("events",), min_plan="starter"))
    r.register(ToolSpec("calendar.find_free_slots", "Find free slots of a given length in a time range.",
                        RiskLevel.LOW, FindSlotsIn, find_free_slots, ("slots",), min_plan="starter"))
    r.register(ToolSpec("calendar.create_event", "Create a calendar event.",
                        RiskLevel.MEDIUM, CreateEventIn, create_event, ("event_id",),
                        verifier=verify_event, external_id_field="event_id", min_plan="starter"))
    r.register(ToolSpec("email.search", "Search the user's mailbox.",
                        RiskLevel.LOW, SearchEmailIn, search_email, ("messages",), min_plan="pro"))
    r.register(ToolSpec("email.send_reply", "Send a reply to a message in the user's inbox.",
                        RiskLevel.HIGH, SendReplyIn, send_reply, ("message_id",),
                        verifier=verify_reply, previewer=preview_reply, external_id_field="message_id",
                        min_plan="pro"))
    r.register(ToolSpec("tasks.list", "List the user's tasks.",
                        RiskLevel.LOW, ListTasksIn, list_tasks, ("tasks",)))
    r.register(ToolSpec("tasks.create", "Create a task for the user.",
                        RiskLevel.MEDIUM, CreateTaskIn, create_task, ("task_id",),
                        verifier=verify_task, external_id_field="task_id"))
    r.register(ToolSpec("reminders.create", "Schedule a reminder notification.",
                        RiskLevel.MEDIUM, CreateReminderIn, create_reminder, ("reminder_id",),
                        verifier=verify_reminder, external_id_field="reminder_id"))
    r.register(ToolSpec("memory.save", "Remember a fact or preference about the user (with their consent).",
                        RiskLevel.MEDIUM, SaveMemoryIn, save_memory, ("memory_id",),
                        verifier=verify_memory, external_id_field="memory_id"))
    r.register(ToolSpec("payments.transfer", "Transfer money. Not supported in the MVP.",
                        RiskLevel.CRITICAL, TransferIn, transfer))
    return r

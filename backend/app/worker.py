"""Background worker: reminders, approval expiry, subscription safety net, housekeeping.

Run: python -m app.worker   (one instance is enough; jobs are idempotent and use row locks on PostgreSQL)
"""

from __future__ import annotations

import logging
import signal
import time
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import models as m
from app.config import get_settings
from app.context import AppContext, build_context
from app.services.chat import post_run_update
from app.services.push import PushMessage
from app.services.subscriptions import expire_lapsed

log = logging.getLogger("worker")
BATCH = 200


def _locked(db: Session, q):
    return q.with_for_update(skip_locked=True) if db.bind.dialect.name == "postgresql" else q


def send_due_reminders(ctx: AppContext, db: Session) -> int:
    now = ctx.clock()
    due = db.scalars(_locked(db, select(m.Reminder).where(m.Reminder.status == "scheduled",
                                                          m.Reminder.scheduled_at <= now)
                             .order_by(m.Reminder.scheduled_at).limit(BATCH))).all()
    for r in due:
        devices = db.scalars(select(m.Device).where(m.Device.user_id == r.user_id, m.Device.revoked_at.is_(None),
                                                    m.Device.push_token.is_not(None))).all()
        ok = [ctx.push.send(PushMessage(token=d.push_token, title="Reminder", body=r.text,
                                        data={"type": "reminder", "reminder_id": r.id})) for d in devices]
        # No device yet: still "sent" (the app shows due reminders in Activities); failed only if every push failed.
        r.status = "failed" if devices and not any(ok) else "sent"
        r.sent_at = now
    return len(due)


def expire_approvals(ctx: AppContext, db: Session) -> int:
    now = ctx.clock()
    stale = db.execute(select(m.ApprovalRequest.run_id, m.ApprovalRequest.user_id).where(
        m.ApprovalRequest.status == "pending", m.ApprovalRequest.expires_at <= now).distinct().limit(BATCH)).all()
    for run_id, user_id in stale:
        run = ctx.orchestrator(db, user_id).advance(user_id, run_id)
        post_run_update(db, run, now)
    return len(stale)


def housekeeping(ctx: AppContext, db: Session) -> None:
    now = ctx.clock()
    db.execute(delete(m.OAuthState).where(m.OAuthState.expires_at < now))
    db.execute(delete(m.IdempotencyKey).where(m.IdempotencyKey.created_at < now - timedelta(days=7)))
    expire_lapsed(db, now)


def run_once(ctx: AppContext) -> dict:
    out = {}
    for name, job in (("reminders", send_due_reminders), ("approvals", expire_approvals),
                      ("housekeeping", housekeeping)):
        with ctx.sessions() as db:
            try:
                out[name] = job(ctx, db)
                db.commit()
            except Exception:
                db.rollback()
                log.exception("job %s failed", name)
    return out


def main(interval_s: float = 30.0) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    ctx = build_context(get_settings())
    stop = False

    def _stop(*_):
        nonlocal stop
        stop = True
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    log.info("worker started")
    while not stop:
        log.debug("tick %s", run_once(ctx))
        for _ in range(int(interval_s * 10)):
            if stop:
                break
            time.sleep(0.1)


if __name__ == "__main__":
    main()

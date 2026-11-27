from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models as m
from app.auth import Identity
from app.errors import Forbidden


def get_or_create_user(db: Session, ident: Identity) -> m.User:
    """First authenticated request provisions the account (profile + free plan)."""
    user = db.scalar(select(m.User).where(m.User.auth_uid == ident.uid))
    if user is None:
        try:
            with db.begin_nested():
                user = m.User(auth_uid=ident.uid, email=ident.email)
                db.add(user)
                db.flush()
                name = (ident.email or "").split("@")[0].replace(".", " ").title()
                db.add(m.UserProfile(user_id=user.id, display_name=name))
                db.add(m.Subscription(user_id=user.id, plan="free", status="active"))
                db.flush()
        except IntegrityError:   # concurrent first request created it
            user = db.scalar(select(m.User).where(m.User.auth_uid == ident.uid))
    if user.status != "active":
        raise Forbidden("account is not active")
    if ident.email and user.email != ident.email:
        user.email = ident.email
    return user

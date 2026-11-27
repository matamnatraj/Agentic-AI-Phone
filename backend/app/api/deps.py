from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app import models as m
from app.context import AppContext
from app.errors import Unauthorized
from app.services.users import get_or_create_user


def get_ctx(request: Request) -> AppContext:
    return request.app.state.ctx


def _db(request: Request) -> Iterator[Session]:
    """One transaction per request: commit on success, roll back on any error (before the response is sent)."""
    db = request.app.state.ctx.sessions()
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def current_user(request: Request, db: Annotated[Session, Depends(_db, scope="function")],
                 authorization: Annotated[str | None, Header()] = None) -> m.User:
    if not authorization or not authorization.startswith("Bearer "):
        raise Unauthorized("missing bearer token")
    ident = request.app.state.ctx.verifier.verify(authorization.removeprefix("Bearer ").strip())
    user = get_or_create_user(db, ident)
    request.state.user_id = user.id
    return user


Ctx = Annotated[AppContext, Depends(get_ctx)]
DB = Annotated[Session, Depends(_db, scope="function")]
CurrentUser = Annotated[m.User, Depends(current_user)]
IdempotencyKey = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=200)]

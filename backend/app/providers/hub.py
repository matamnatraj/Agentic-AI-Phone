"""Pick each user's real or simulated provider for every tool family."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models as m
from app.agent.tools.base import ToolError
from app.crypto import TokenCipher
from app.integrations.google_oauth import FEATURE_SCOPES, GoogleOAuthClient, TokenSource
from app.providers.google import Gmail, GoogleCalendar
from app.providers.local import MemoryStore, ReminderStore, TaskStore
from app.providers.mock import MockWorld


class NotConnected:
    """Stands in for a provider the user hasn't connected; every call fails clearly."""

    def __init__(self, what: str) -> None:
        self.what = what

    def __getattr__(self, name: str) -> Any:
        def fail(*a: Any, **kw: Any) -> Any:
            raise ToolError(f"{self.what} is not connected. Connect it under Integrations.")
        return fail


@dataclass
class UserProviders:
    calendar: Any
    mail: Any
    tasks: TaskStore
    reminders: ReminderStore
    memory: MemoryStore
    plan: str


class ProviderResolver:
    def __init__(self, db: Session, cipher: TokenCipher, oauth: GoogleOAuthClient, http: httpx.Client,
                 mock_world: MockWorld | None, clock) -> None:
        self.db, self.cipher, self.oauth, self.http = db, cipher, oauth, http
        self.mock_world, self.clock = mock_world, clock
        self._cache: dict[str, UserProviders] = {}

    def __call__(self, user_id: str) -> UserProviders:
        if user_id not in self._cache:
            self._cache[user_id] = self._build(user_id)
        return self._cache[user_id]

    def _build(self, user_id: str) -> UserProviders:
        integ = self.db.scalar(select(m.Integration).where(m.Integration.user_id == user_id,
                                                           m.Integration.provider == "google",
                                                           m.Integration.status == "connected"))
        scopes = set(integ.scopes) if integ else set()
        tokens = TokenSource(self.db, self.cipher, self.oauth, integ, self.clock) if integ else None
        calendar: Any = NotConnected("Google Calendar")
        mail: Any = NotConnected("Gmail")
        if tokens and set(FEATURE_SCOPES["calendar"]) <= scopes:
            calendar = GoogleCalendar(tokens, self.http)
        if tokens and set(FEATURE_SCOPES["email"]) <= scopes:
            mail = Gmail(tokens, self.http)
        if self.mock_world is not None and (isinstance(calendar, NotConnected) or isinstance(mail, NotConnected)):
            profile = self.db.get(m.UserProfile, user_id)
            self.mock_world.ensure_seeded(user_id, self.clock(), profile.timezone if profile else "UTC",
                                          profile.display_name if profile else "")
            calendar = self.mock_world.calendar if isinstance(calendar, NotConnected) else calendar
            mail = self.mock_world.mail if isinstance(mail, NotConnected) else mail
        sub = self.db.scalar(select(m.Subscription).where(m.Subscription.user_id == user_id))
        plan = sub.plan if sub and sub.status in ("active", "grace") else "free"
        return UserProviders(calendar=calendar, mail=mail, tasks=TaskStore(self.db),
                             reminders=ReminderStore(self.db), memory=MemoryStore(self.db), plan=plan)

"""Client-supplied ids are validated before they reach a UUID column (PostgreSQL rejects malformed UUIDs)."""

from __future__ import annotations

import uuid


def valid_id(value: str | None) -> bool:
    if not value:
        return False
    try:
        uuid.UUID(value)
        return True
    except (ValueError, AttributeError, TypeError):
        return False

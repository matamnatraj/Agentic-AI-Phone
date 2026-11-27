"""Application errors, mapped to the standard error body {"error": {"code", "message"}}."""

from __future__ import annotations


class AppError(Exception):
    status = 400
    code = "bad_request"

    def __init__(self, message: str = "", **extra) -> None:
        super().__init__(message or self.code)
        self.message = message or self.code
        self.extra = extra


class NotFound(AppError):
    status, code = 404, "not_found"


class Conflict(AppError):
    status, code = 409, "conflict"


class Unauthorized(AppError):
    status, code = 401, "unauthorized"


class Forbidden(AppError):
    status, code = 403, "forbidden"


class PlanRequired(AppError):
    status, code = 402, "plan_upgrade_required"


class QuotaExceeded(AppError):
    status, code = 429, "quota_exceeded"


class RateLimited(AppError):
    status, code = 429, "rate_limited"


class ServiceUnavailable(AppError):
    status, code = 503, "service_unavailable"

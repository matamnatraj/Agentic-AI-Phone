"""FastAPI application. Run: uvicorn app.main:app"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
import uuid
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import core, other
from app.config import get_settings
from app.context import AppContext, build_context
from app.errors import AppError

log = logging.getLogger("app")


def _err(status: int, code: str, message: str, request_id: str = "", **extra) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message,
                                                               "request_id": request_id, **extra}})


class RateLimiter:
    """Sliding window per caller (bearer token or IP). Swap for Redis when running several API instances."""

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and q[0] < now - 60:
                q.popleft()
            if len(q) >= self.per_minute:
                return False
            q.append(now)
            return True


def create_app(ctx: AppContext | None = None) -> FastAPI:
    ctx = ctx or build_context(get_settings())
    app = FastAPI(title="Agentic Assistant API", version="1.0.0",
                  docs_url=None if ctx.settings.is_production else "/docs")
    app.state.ctx = ctx
    limiter = RateLimiter(ctx.settings.rate_limit_per_minute)

    if ctx.settings.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=ctx.settings.cors_origins, allow_methods=["*"],
                           allow_headers=["*"])

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex
        request.state.request_id = rid
        auth = request.headers.get("authorization")
        key = hashlib.sha256(auth.encode()).hexdigest() if auth else (request.client.host if request.client else "?")
        if request.url.path.startswith("/v1/") and not limiter.allow(key):
            return _err(429, "rate_limited", "Too many requests", rid)
        start = time.perf_counter()
        response = await call_next(request)
        response.headers["x-request-id"] = rid
        log.info("%s %s %s %.0fms", request.method, request.url.path, response.status_code,
                 (time.perf_counter() - start) * 1000)
        return response

    @app.exception_handler(AppError)
    async def app_error(request: Request, e: AppError):
        return _err(e.status, e.code, e.message, getattr(request.state, "request_id", ""), **e.extra)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, e: RequestValidationError):
        details = [{"loc": list(x["loc"]), "msg": x["msg"]} for x in e.errors()]
        return _err(422, "validation_error", "Request validation failed",
                    getattr(request.state, "request_id", ""), details=details)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, e: Exception):
        log.exception("unhandled error")
        return _err(500, "internal_error", "Something went wrong", getattr(request.state, "request_id", ""))

    app.include_router(core.router)
    app.include_router(other.router)
    return app


def factory() -> FastAPI:
    """Entry point: uvicorn app.main:factory --factory"""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    return create_app()

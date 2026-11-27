"""Settings, read from environment variables (see .env.example)."""

from __future__ import annotations

import os
from functools import lru_cache

from pydantic import BaseModel, Field


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    return default if v is None else v.strip().lower() in ("1", "true", "yes", "on")


class Settings(BaseModel):
    env: str = "dev"                                  # dev | test | staging | production
    database_url: str = "sqlite:///./dev.db"
    public_base_url: str = "http://localhost:8000"

    # Auth: "firebase" verifies Firebase ID tokens; "dev" accepts `dev:<uid>[:<email>]` tokens (never in production).
    auth_mode: str = "dev"
    firebase_project_id: str = ""

    # Fernet key for OAuth tokens at rest (generate: python -m scripts.genkey). Use a KMS-backed secret in production.
    token_encryption_key: str = ""

    # LLM
    llm_provider: str = "fake"                        # fake | openai | anthropic
    llm_model: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""                            # OpenAI-compatible endpoint override
    planner: str = "rule"                             # rule | llm | hybrid
    llm_timeout_s: float = 30.0

    # Integrations
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = ""
    demo_providers: bool = True                       # simulated calendar/mail when no Google account is connected

    # Subscriptions
    billing_mode: str = "dev"                         # dev | live
    google_play_package: str = ""
    google_service_account_json: str = ""             # path to service-account JSON (Play Developer API)
    apple_bundle_id: str = ""
    apple_root_ca_sha256: list[str] = Field(default_factory=list)   # pinned Apple root CA fingerprints (hex)
    webhook_shared_secret: str = ""

    # Limits
    rate_limit_per_minute: int = 60
    approval_ttl_hours: int = 24
    cors_origins: list[str] = Field(default_factory=list)

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    def validate_for_runtime(self) -> None:
        """Refuse to start with unsafe settings outside dev/test."""
        if self.env in ("dev", "test"):
            return
        problems = []
        if self.auth_mode != "firebase":
            problems.append("AUTH_MODE must be 'firebase'")
        if not self.firebase_project_id:
            problems.append("FIREBASE_PROJECT_ID is required")
        if not self.token_encryption_key:
            problems.append("TOKEN_ENCRYPTION_KEY is required")
        if self.database_url.startswith("sqlite"):
            problems.append("DATABASE_URL must point to PostgreSQL")
        if self.billing_mode != "live":
            problems.append("BILLING_MODE must be 'live'")
        if self.demo_providers:
            problems.append("DEMO_PROVIDERS must be false")
        if self.llm_provider == "fake":
            problems.append("LLM_PROVIDER must not be 'fake'")
        if problems:
            raise RuntimeError("Unsafe configuration: " + "; ".join(problems))


def _list(name: str) -> list[str]:
    return [x.strip() for x in _env(name).split(",") if x.strip()]


def load_settings() -> Settings:
    return Settings(
        env=_env("APP_ENV", "dev"),
        database_url=_env("DATABASE_URL", "sqlite:///./dev.db"),
        public_base_url=_env("PUBLIC_BASE_URL", "http://localhost:8000"),
        auth_mode=_env("AUTH_MODE", "dev"),
        firebase_project_id=_env("FIREBASE_PROJECT_ID"),
        token_encryption_key=_env("TOKEN_ENCRYPTION_KEY"),
        llm_provider=_env("LLM_PROVIDER", "fake"),
        llm_model=_env("LLM_MODEL"),
        llm_api_key=_env("LLM_API_KEY"),
        llm_base_url=_env("LLM_BASE_URL"),
        planner=_env("PLANNER", "rule"),
        google_client_id=_env("GOOGLE_CLIENT_ID"),
        google_client_secret=_env("GOOGLE_CLIENT_SECRET"),
        google_redirect_uri=_env("GOOGLE_REDIRECT_URI"),
        demo_providers=_bool("DEMO_PROVIDERS", True),
        billing_mode=_env("BILLING_MODE", "dev"),
        google_play_package=_env("GOOGLE_PLAY_PACKAGE"),
        google_service_account_json=_env("GOOGLE_SERVICE_ACCOUNT_JSON"),
        apple_bundle_id=_env("APPLE_BUNDLE_ID"),
        apple_root_ca_sha256=_list("APPLE_ROOT_CA_SHA256"),
        webhook_shared_secret=_env("WEBHOOK_SHARED_SECRET"),
        rate_limit_per_minute=int(_env("RATE_LIMIT_PER_MINUTE", "60")),
        approval_ttl_hours=int(_env("APPROVAL_TTL_HOURS", "24")),
        cors_origins=_list("CORS_ORIGINS"),
    )


@lru_cache
def get_settings() -> Settings:
    return load_settings()

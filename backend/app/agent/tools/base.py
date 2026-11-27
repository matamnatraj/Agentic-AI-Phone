"""Tool contract and registry (DPR section 15).

Every tool declares a risk level, a strict input schema, the output fields it
must return, and optionally a verifier that re-reads the provider to prove the
side effect really happened.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.agent.domain import RiskLevel


class ToolError(Exception):
    """Permanent failure: do not retry."""

    retryable = False


class TransientToolError(ToolError):
    """Timeout / 5xx / connection reset: safe to retry with the same idempotency key."""

    retryable = True


@dataclass
class ToolContext:
    user_id: str
    run_id: str
    step_id: str
    idempotency_key: str
    now: datetime
    providers: Any  # app.providers.ProviderHub


Handler = Callable[[ToolContext, BaseModel], dict[str, Any]]
Verifier = Callable[[ToolContext, BaseModel, dict[str, Any]], bool]
Previewer = Callable[[ToolContext, BaseModel], dict[str, Any]]


@dataclass
class ToolSpec:
    name: str
    description: str
    risk_level: RiskLevel
    input_model: type[BaseModel]
    handler: Handler
    required_output: tuple[str, ...] = ()
    verifier: Verifier | None = None
    # Backend-computed, human-readable view of the action for the approval card
    # (e.g. the *real* recipient of an email), so the user never approves
    # model-written text describing the action.
    previewer: Previewer | None = None
    external_id_field: str | None = None
    min_plan: str = "free"           # subscription gating (app.plans)
    tags: tuple[str, ...] = field(default_factory=tuple)

    @property
    def has_side_effects(self) -> bool:
        return self.risk_level is not RiskLevel.LOW

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "risk_level": self.risk_level.value,
            "requires_confirmation": self.risk_level in (RiskLevel.MEDIUM, RiskLevel.HIGH),
            "input_schema": self.input_model.model_json_schema(),
            "output_fields": list(self.required_output),
            "min_plan": self.min_plan,
        }


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._tools:
            raise ValueError(f"duplicate tool {spec.name}")
        if spec.has_side_effects and spec.risk_level is not RiskLevel.CRITICAL and spec.verifier is None:
            raise ValueError(f"side-effecting tool {spec.name} must declare a verifier")
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def all(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def describe_all(self) -> list[dict[str, Any]]:
        return [t.describe() for t in self._tools.values()]

"""Provider-neutral model interface (DPR section 7: no lock-in to one LLM vendor)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

Effort = Literal["low", "medium", "high"]


@dataclass
class LLMResult:
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    refused: bool = False


class LLMError(Exception):
    """Model call failed (network, quota, provider error). Callers degrade gracefully."""


class ChatModel(Protocol):
    name: str

    def chat(self, system: str, messages: list[dict[str, str]], *, max_tokens: int = 4000,
             effort: Effort = "low") -> LLMResult: ...


class MeteredModel:
    """Wraps a ChatModel; reports token usage after every call (-> usage_records)."""

    def __init__(self, inner: ChatModel, on_usage: Callable[[LLMResult], None]) -> None:
        self.inner, self.on_usage, self.name = inner, on_usage, inner.name

    def chat(self, system: str, messages: list[dict[str, str]], *, max_tokens: int = 4000,
             effort: Effort = "low") -> LLMResult:
        result = self.inner.chat(system, messages, max_tokens=max_tokens, effort=effort)
        self.on_usage(result)
        return result

    def complete(self, system: str, user: str) -> str:
        """Adapter for app.agent.planner.ChatModel (planning needs more reasoning than chat)."""
        result = self.chat(system, [{"role": "user", "content": user}], max_tokens=8000, effort="medium")
        if result.refused:
            raise LLMError("model declined the request")
        return result.text

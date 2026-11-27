"""Deterministic offline model for development and tests. Never used in production (config refuses it)."""

from __future__ import annotations

from app.llm.base import Effort, LLMResult


class FakeModel:
    name = "fake-dev-model"

    def chat(self, system: str, messages: list[dict[str, str]], *, max_tokens: int = 4000,
             effort: Effort = "low") -> LLMResult:
        last = messages[-1]["content"] if messages else ""
        text = ("(development model) I can prepare your day, set reminders and remember preferences. "
                "Connect a real language model (LLM_PROVIDER) for open conversation. "
                f"You said: {last[:200]}")
        return LLMResult(text=text, model=self.name, input_tokens=len(system + last) // 4,
                         output_tokens=len(text) // 4)


def build_model(settings, http=None):
    if settings.llm_provider == "anthropic":
        from app.llm.anthropic_model import AnthropicModel
        return AnthropicModel(settings.llm_api_key, settings.llm_model, settings.llm_timeout_s)
    if settings.llm_provider == "openai":
        from app.llm.openai_compat import OpenAICompatModel
        return OpenAICompatModel(settings.llm_api_key, settings.llm_model, settings.llm_base_url, http,
                                 settings.llm_timeout_s)
    return FakeModel()

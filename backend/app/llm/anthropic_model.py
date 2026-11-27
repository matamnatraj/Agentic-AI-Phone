"""Claude adapter using the official Anthropic Python SDK."""

from __future__ import annotations

import anthropic

from app.llm.base import Effort, LLMError, LLMResult

DEFAULT_MODEL = "claude-opus-5-5"


class AnthropicModel:
    def __init__(self, api_key: str = "", model: str = "", timeout_s: float = 60.0, http_client=None) -> None:
        # With no explicit key the SDK resolves credentials from the environment (ANTHROPIC_API_KEY, ...).
        kw: dict = {"api_key": api_key} if api_key else {}
        if http_client is not None:
            kw["http_client"] = http_client
        self.client = anthropic.Anthropic(timeout=timeout_s, max_retries=2, **kw)
        self.name = model or DEFAULT_MODEL

    def chat(self, system: str, messages: list[dict[str, str]], *, max_tokens: int = 4000,
             effort: Effort = "low") -> LLMResult:
        try:
            response = self.client.beta.messages.create(
                model=self.name,
                max_tokens=max_tokens,
                system=system,
                messages=messages,
                output_config={"effort": effort},
                # On a safety decline the API retries on a suitable fallback model within the same call.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.RateLimitError as e:
            raise LLMError("model rate limited") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"model error {e.status_code}") from e
        except anthropic.APIConnectionError as e:
            raise LLMError("model unreachable") from e
        text = "".join(b.text for b in response.content if b.type == "text")
        return LLMResult(text=text, model=response.model, input_tokens=response.usage.input_tokens,
                         output_tokens=response.usage.output_tokens, refused=response.stop_reason == "refusal")

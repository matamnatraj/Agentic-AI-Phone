"""Adapter for OpenAI-compatible Chat Completions endpoints (OpenAI, Azure OpenAI, many local servers)."""

from __future__ import annotations

import httpx

from app.llm.base import Effort, LLMError, LLMResult


class OpenAICompatModel:
    def __init__(self, api_key: str, model: str, base_url: str = "", http: httpx.Client | None = None,
                 timeout_s: float = 60.0) -> None:
        if not model:
            raise ValueError("LLM_MODEL is required for the openai provider")
        self.api_key, self.name = api_key, model
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.http, self.timeout = http or httpx.Client(), timeout_s

    def chat(self, system: str, messages: list[dict[str, str]], *, max_tokens: int = 4000,
             effort: Effort = "low") -> LLMResult:
        try:
            r = self.http.post(f"{self.base_url}/chat/completions", timeout=self.timeout,
                               headers={"Authorization": f"Bearer {self.api_key}"},
                               json={"model": self.name, "max_tokens": max_tokens,
                                     "messages": [{"role": "system", "content": system}, *messages]})
        except httpx.HTTPError as e:
            raise LLMError("model unreachable") from e
        if r.status_code != 200:
            raise LLMError(f"model error {r.status_code}")
        body = r.json()
        choice = body["choices"][0]
        usage = body.get("usage", {})
        return LLMResult(text=choice["message"].get("content") or "", model=body.get("model", self.name),
                         input_tokens=usage.get("prompt_tokens", 0), output_tokens=usage.get("completion_tokens", 0),
                         refused=bool(choice["message"].get("refusal")))

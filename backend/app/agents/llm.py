"""Provider-independent LLM interface.

All supported providers expose OpenAI-compatible chat completions:
OpenRouter (hosted, default), any OpenAI-compatible API, or a local Ollama
server. A deterministic FakeLLM is provided for automated tests and demo
mode — never presented as real model output.
"""

from __future__ import annotations

import httpx

from backend.app.core.config import get_settings


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        settings = get_settings()
        self.provider = provider or settings.llm_provider
        self.model = model or settings.llm_model
        self.temperature = settings.llm_temperature
        self.max_tokens = settings.llm_max_tokens
        if self.provider == "openrouter":
            self.base_url = base_url or settings.openrouter_base_url
            self.api_key = api_key or settings.openrouter_api_key
        elif self.provider == "ollama":
            self.base_url = base_url or f"{settings.ollama_base_url}/v1"
            self.api_key = api_key or "ollama"  # Ollama ignores the key
        elif self.provider == "openai-compatible":
            if not base_url:
                raise LLMError("openai-compatible provider requires base_url")
            self.base_url = base_url
            self.api_key = api_key or settings.openrouter_api_key
        else:
            raise LLMError(f"Unknown LLM provider: {self.provider}")

    def complete(self, system: str, user: str) -> tuple[str, int]:
        """Return (completion_text, tokens_used)."""
        if self.provider in {"openrouter", "openai-compatible"} and not self.api_key:
            raise LLMError(
                f"API key is not set for provider {self.provider}; configure it or "
                "switch LLM_PROVIDER=ollama for a local model."
            )
        resp = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
            timeout=120.0,
        )
        if resp.status_code != 200:
            raise LLMError(f"LLM request failed ({resp.status_code}): {resp.text[:500]}")
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        tokens = int(data.get("usage", {}).get("total_tokens", 0))
        return content, tokens


class FakeLLM:
    """Deterministic LLM stub for tests/demo mode. Responses are canned and
    clearly labeled; useful for exercising the workflow without credentials."""

    provider = "fake"

    def complete(self, system: str, user: str) -> tuple[str, int]:
        if "classification agent" in system:
            return (
                '{"category": "bug", "priority": "high", "confidence": 0.7, '
                '"summary": "demo classification", "suggested_labels": ["bug"], '
                '"missing_information": [], '
                '"suggested_next_action": "reproduce locally"}',
                0,
            )
        if "test generation agent" in system:
            return (
                "# DEMO-MODE GENERATED TEST — not produced by a real model\n"
                "def test_regression_placeholder():\n"
                "    assert True  # replace with a real reproduction\n",
                0,
            )
        if "patch generation agent" in system:
            return "# DEMO-MODE: no patch generated without a configured LLM\n", 0
        return "demo mode response", 0

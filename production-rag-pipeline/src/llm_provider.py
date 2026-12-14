"""LLM provider adapters.

Two explicit modes, never silently substituted:
- MOCK: deterministic extractive provider over the supplied evidence blocks.
- LIVE: an OpenAI-compatible HTTP endpoint (hosted API or local server such as
  Ollama at http://127.0.0.1:11434/v1). No specific commercial API is assumed;
  availability is verified with probe_models() before a live model is chosen.

Providers only ever call the configured HTTP endpoint. They have no shell,
filesystem, or database access.
"""

import re
from typing import Protocol

import httpx

from src.config import Settings
from src.schemas import ExecutionMode


class LLMProviderError(RuntimeError):
    """Raised when a provider call fails or returns unusable output."""


class LLMProvider(Protocol):
    def complete(
        self, system: str, user: str, timeout: float | None = None
    ) -> str: ...


_EVIDENCE_RE = re.compile(
    r"\[(\d+)\]\s*\(source:[^)]*\)\s*(.*?)(?=\n\[\d+\]\s*\(source:|\Z)",
    re.DOTALL,
)


def _first_sentences(text: str, max_chars: int = 220, sentences: int = 2) -> str:
    text = " ".join(text.split())
    parts = re.split(r"(?<=[.!?])\s+", text)
    out = " ".join(parts[:sentences]).strip()
    if len(out) > max_chars:
        out = out[:max_chars].rsplit(" ", 1)[0].strip()
    return out


class MockLLMProvider:
    """Deterministic offline provider for MOCK mode and tests.

    Parses the numbered evidence blocks produced by generator.build_user_prompt
    and answers extractively, citing only markers that were actually supplied.
    It invents nothing and performs no I/O.
    """

    def complete(
        self, system: str, user: str, timeout: float | None = None
    ) -> str:
        blocks = _EVIDENCE_RE.findall(user)
        if not blocks:
            return "Insufficient evidence is available to answer this question reliably."
        sentences: list[str] = []
        for marker, text in blocks[:2]:
            snippet = _first_sentences(text)
            if snippet:
                sentences.append(f"{snippet} [{marker}]")
        if not sentences:
            return "Insufficient evidence is available to answer this question reliably."
        return " ".join(sentences)


class OpenAICompatibleProvider:
    """Calls an OpenAI-compatible /chat/completions endpoint over HTTP."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        default_timeout: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.default_timeout = default_timeout
        self._transport = transport

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _client(self, timeout: float) -> httpx.Client:
        return httpx.Client(
            timeout=timeout, transport=self._transport, headers=self._headers()
        )

    def complete(
        self, system: str, user: str, timeout: float | None = None
    ) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.0,
        }
        try:
            with self._client(timeout or self.default_timeout) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions", json=payload
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            raise LLMProviderError(
                f"LLM endpoint returned HTTP {exc.response.status_code}"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"LLM request failed: {type(exc).__name__}") from exc
        except ValueError as exc:
            raise LLMProviderError("LLM endpoint returned invalid JSON") from exc
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError("LLM response missing choices[0].message.content") from exc
        if not isinstance(content, str) or not content.strip():
            raise LLMProviderError("LLM response content is empty")
        return content.strip()

    def list_models(self) -> list[str]:
        try:
            with self._client(10.0) as client:
                response = client.get(f"{self.base_url}/models")
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            raise LLMProviderError(
                f"LLM models endpoint returned HTTP {exc.response.status_code}"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError(
                f"LLM models request failed: {type(exc).__name__}"
            ) from exc
        except ValueError as exc:
            raise LLMProviderError("LLM models endpoint returned invalid JSON") from exc
        models = []
        for item in data.get("data", []) if isinstance(data, dict) else []:
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                models.append(item["id"])
        return sorted(models)


def probe_models(
    base_url: str, api_key: str, timeout: float = 10.0
) -> tuple[list[str], str | None]:
    """Verify endpoint/model availability without raising. Returns (models, error)."""
    provider = OpenAICompatibleProvider(
        base_url=base_url, api_key=api_key, model="", default_timeout=timeout
    )
    try:
        return provider.list_models(), None
    except LLMProviderError as exc:
        return [], str(exc)


def get_provider(settings: Settings) -> LLMProvider:
    if settings.execution_mode == ExecutionMode.MOCK:
        return MockLLMProvider()
    return OpenAICompatibleProvider(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        default_timeout=settings.llm_timeout_seconds,
    )

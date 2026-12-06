"""Async LLM provider adapters (OpenAI-compatible, Anthropic, Gemini, Mock)."""

from __future__ import annotations

import json
import time
import urllib.parse
from abc import ABC, abstractmethod
from typing import Any

import certifi
import httpx

from app.llm.crypto import redact_secret_from_text
from app.llm.types import LLMProviderError, LLMRequest, LLMResponse
from app.packs.registry import registry
from app.security_net import validate_model_name

DEFAULT_TIMEOUT_SECONDS = 90.0


def _make_async_client(timeout: float = DEFAULT_TIMEOUT_SECONDS) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout, verify=certifi.where())


class BaseLLMProvider(ABC):
    """Abstract async LLM provider."""

    provider_name: str = "base"
    api_key: str = ""
    _http_client: httpx.AsyncClient | None = None

    @abstractmethod
    async def complete(self, request: LLMRequest) -> LLMResponse:
        ...

    async def _post_json(
        self,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
        secret_to_redact: str = "",
        *,
        retry_without_key_on_400: str | None = None,
    ) -> tuple[dict[str, Any], int]:
        """POST JSON payload, redact secrets BEFORE truncating errors, and parse JSON safely."""
        t0 = time.perf_counter()
        owns_client = self._http_client is None
        client = self._http_client or _make_async_client()
        try:
            resp = await client.post(url, headers=headers, json=payload)
            if (
                retry_without_key_on_400
                and resp.status_code == 400
                and retry_without_key_on_400 in payload
            ):
                fallback_payload = {
                    k: v for k, v in payload.items() if k != retry_without_key_on_400
                }
                resp = await client.post(url, headers=headers, json=fallback_payload)
            if resp.status_code >= 400:
                body = redact_secret_from_text(resp.text, secret_to_redact)[:500]
                raise LLMProviderError(
                    f"{self.provider_name} HTTP {resp.status_code}: {body}"
                )
            data = resp.json()
            if not isinstance(data, dict):
                raise ValueError("Expected JSON object response from LLM provider.")
        except (httpx.HTTPError, ValueError) as exc:
            msg = redact_secret_from_text(str(exc), secret_to_redact)[:500]
            raise LLMProviderError(f"{self.provider_name} request error: {msg}") from exc
        finally:
            if owns_client:
                await client.aclose()

        latency_ms = int((time.perf_counter() - t0) * 1000)
        return data, latency_ms

    async def test_connection(self, model: str) -> tuple[bool, int, str]:
        """Run a minimal ping prompt to verify credentials and connectivity."""
        t0 = time.perf_counter()
        try:
            resp = await self.complete(
                LLMRequest(
                    stage="fast_screen",
                    system_prompt='Return valid JSON: {"status": "ok"}',
                    user_prompt="Ping. Respond with JSON only.",
                    model=model,
                    temperature=0.0,
                    max_tokens=64,
                    json_mode=True,
                )
            )
            elapsed = int((time.perf_counter() - t0) * 1000)
            return True, elapsed, f"Connected ({resp.model or model}, {len(resp.content)} chars)."
        except Exception as exc:  # noqa: BLE001
            elapsed = int((time.perf_counter() - t0) * 1000)
            safe_err = redact_secret_from_text(str(exc), getattr(self, "api_key", ""))[:300]
            return False, elapsed, safe_err


class OpenAICompatibleProvider(BaseLLMProvider):
    """Adapter for OpenAI, DeepSeek, OpenRouter, Qwen, Ollama, and vLLM chat APIs."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        provider_name: str = "openai",
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.provider_name = provider_name
        self._http_client = http_client

    async def complete(self, request: LLMRequest) -> LLMResponse:
        url = f"{self.base_url}/chat/completions"
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload: dict[str, Any] = {
            "model": request.model,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": request.user_prompt},
            ],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        if request.json_mode:
            payload["response_format"] = {"type": "json_object"}

        data, latency_ms = await self._post_json(
            url=url,
            headers=headers,
            payload=payload,
            secret_to_redact=self.api_key,
            retry_without_key_on_400="response_format",
        )
        choices = data.get("choices") or []
        if not choices:
            raise LLMProviderError(f"{self.provider_name} returned empty choices.")
        content = choices[0].get("message", {}).get("content") or ""
        usage = data.get("usage") or {}
        return LLMResponse(
            content=content,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            latency_ms=latency_ms,
            model=str(data.get("model") or request.model),
            provider_name=self.provider_name,
        )


class AnthropicProvider(BaseLLMProvider):
    """Adapter for Anthropic Messages API (/v1/messages)."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.anthropic.com",
        provider_name: str = "anthropic",
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = (base_url or "https://api.anthropic.com").rstrip("/")
        self.provider_name = provider_name
        self._http_client = http_client

    async def complete(self, request: LLMRequest) -> LLMResponse:
        endpoint = (
            f"{self.base_url}/messages"
            if self.base_url.endswith("/v1")
            else f"{self.base_url}/v1/messages"
        )
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }
        payload: dict[str, Any] = {
            "model": request.model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "system": request.system_prompt,
            "messages": [{"role": "user", "content": request.user_prompt}],
        }

        data, latency_ms = await self._post_json(
            url=endpoint,
            headers=headers,
            payload=payload,
            secret_to_redact=self.api_key,
        )
        blocks = data.get("content") or []
        text_parts = [
            str(b.get("text", ""))
            for b in blocks
            if isinstance(b, dict) and b.get("type") == "text"
        ]
        content = "\n".join(part for part in text_parts if part)
        usage = data.get("usage") or {}
        return LLMResponse(
            content=content,
            prompt_tokens=int(usage.get("input_tokens") or 0),
            completion_tokens=int(usage.get("output_tokens") or 0),
            latency_ms=latency_ms,
            model=str(data.get("model") or request.model),
            provider_name=self.provider_name,
        )


class GeminiProvider(BaseLLMProvider):
    """Adapter for Google Gemini generateContent REST API."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        provider_name: str = "gemini",
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = (
            base_url or "https://generativelanguage.googleapis.com/v1beta"
        ).rstrip("/")
        self.provider_name = provider_name
        self._http_client = http_client

    async def complete(self, request: LLMRequest) -> LLMResponse:
        try:
            safe_model = validate_model_name(request.model)
        except ValueError as exc:
            raise LLMProviderError(f"gemini invalid model name: {exc}") from exc

        encoded_model = urllib.parse.quote(safe_model, safe="._-")
        url = f"{self.base_url}/models/{encoded_model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }
        gen_config: dict[str, Any] = {
            "temperature": request.temperature,
            "maxOutputTokens": request.max_tokens,
        }
        if request.json_mode:
            gen_config["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": request.system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": request.user_prompt}]}],
            "generationConfig": gen_config,
        }

        data, latency_ms = await self._post_json(
            url=url,
            headers=headers,
            payload=payload,
            secret_to_redact=self.api_key,
        )
        candidates = data.get("candidates") or []
        if not candidates:
            raise LLMProviderError("gemini returned no candidates.")
        parts = candidates[0].get("content", {}).get("parts") or []
        content = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
        usage = data.get("usageMetadata") or {}
        return LLMResponse(
            content=content,
            prompt_tokens=int(usage.get("promptTokenCount") or 0),
            completion_tokens=int(usage.get("candidatesTokenCount") or 0),
            latency_ms=latency_ms,
            model=safe_model,
            provider_name=self.provider_name,
        )


class MockProvider(BaseLLMProvider):
    """Deterministic zero-cost local provider delegating to registered ExamPack mock hooks."""

    def __init__(self, provider_name: str = "Mock (Local Dev)") -> None:
        self.provider_name = provider_name

    async def complete(self, request: LLMRequest) -> LLMResponse:
        t0 = time.perf_counter()
        ctx = dict(request.context)
        pack_id = str(ctx.get("pack_id") or "").strip()

        pack = None
        if pack_id and pack_id in registry.list_ids():
            pack = registry.get(pack_id)
        else:
            pack_ids = registry.list_ids()
            if pack_ids:
                pack = registry.get(pack_ids[0])

        if pack is not None:
            payload_obj: Any = pack.mock_stage_response(request.stage, ctx)
            content = json.dumps(payload_obj, ensure_ascii=False)
        else:
            content = json.dumps({"status": "ok", "stage": request.stage})

        latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
        prompt_tokens = max(50, len(request.system_prompt + request.user_prompt) // 4)
        completion_tokens = max(30, len(content) // 4)
        return LLMResponse(
            content=content,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
            model=request.model or "mock-jre-v1",
            provider_name=self.provider_name,
        )

    async def test_connection(self, model: str) -> tuple[bool, int, str]:
        return True, 1, f"Mock provider ready ({model or 'mock-jre-v1'})."


def build_provider(
    provider_type: str,
    api_key: str = "",
    base_url: str | None = None,
    provider_name: str | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> BaseLLMProvider:
    """Instantiate a concrete BaseLLMProvider from provider_type & credentials."""
    ptype = provider_type.strip().lower()
    name = provider_name or ptype
    if ptype == "mock":
        return MockProvider(provider_name=name)
    if ptype == "openai":
        return OpenAICompatibleProvider(
            api_key=api_key,
            base_url=base_url or "https://api.openai.com/v1",
            provider_name=name,
            http_client=http_client,
        )
    if ptype == "openai_compatible":
        if not base_url:
            raise LLMProviderError("base_url is required for openai_compatible providers.")
        return OpenAICompatibleProvider(
            api_key=api_key,
            base_url=base_url,
            provider_name=name,
            http_client=http_client,
        )
    if ptype == "anthropic":
        return AnthropicProvider(
            api_key=api_key,
            base_url=base_url or "https://api.anthropic.com",
            provider_name=name,
            http_client=http_client,
        )
    if ptype == "gemini":
        return GeminiProvider(
            api_key=api_key,
            base_url=base_url or "https://generativelanguage.googleapis.com/v1beta",
            provider_name=name,
            http_client=http_client,
        )
    raise LLMProviderError(f"Unsupported LLM provider type: '{provider_type}'.")

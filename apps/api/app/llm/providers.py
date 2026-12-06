"""Async LLM provider adapters (OpenAI-compatible, Anthropic, Gemini, Mock)."""

from __future__ import annotations

import inspect
import json
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any

import certifi
import httpx
from pydantic import BaseModel

from app.llm.crypto import redact_secret_from_text
from app.llm.types import LLMProviderError, LLMRequest, LLMResponse

DEFAULT_TIMEOUT_SECONDS = 90.0


def _make_async_client(timeout: float = DEFAULT_TIMEOUT_SECONDS) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout, verify=certifi.where())


class BaseLLMProvider(ABC):
    """Abstract async LLM provider."""

    provider_name: str = "base"

    @abstractmethod
    async def complete(self, request: LLMRequest) -> LLMResponse:
        ...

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
            return False, elapsed, str(exc)[:300]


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

        t0 = time.perf_counter()
        owns_client = self._http_client is None
        client = self._http_client or _make_async_client()
        try:
            resp = await client.post(url, headers=headers, json=payload)
            # Some OpenAI-compatible endpoints reject response_format; retry once without it.
            if resp.status_code == 400 and "response_format" in payload:
                payload.pop("response_format", None)
                resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code >= 400:
                body = redact_secret_from_text(resp.text[:500], self.api_key)
                raise LLMProviderError(
                    f"{self.provider_name} HTTP {resp.status_code}: {body}"
                )
            data = resp.json()
        except httpx.HTTPError as exc:
            msg = redact_secret_from_text(str(exc), self.api_key)
            raise LLMProviderError(f"{self.provider_name} network error: {msg}") from exc
        finally:
            if owns_client:
                await client.aclose()

        latency_ms = int((time.perf_counter() - t0) * 1000)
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

        t0 = time.perf_counter()
        owns_client = self._http_client is None
        client = self._http_client or _make_async_client()
        try:
            resp = await client.post(endpoint, headers=headers, json=payload)
            if resp.status_code >= 400:
                body = redact_secret_from_text(resp.text[:500], self.api_key)
                raise LLMProviderError(f"anthropic HTTP {resp.status_code}: {body}")
            data = resp.json()
        except httpx.HTTPError as exc:
            msg = redact_secret_from_text(str(exc), self.api_key)
            raise LLMProviderError(f"anthropic network error: {msg}") from exc
        finally:
            if owns_client:
                await client.aclose()

        latency_ms = int((time.perf_counter() - t0) * 1000)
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
        url = f"{self.base_url}/models/{request.model}:generateContent"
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

        t0 = time.perf_counter()
        owns_client = self._http_client is None
        client = self._http_client or _make_async_client()
        try:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code >= 400:
                body = redact_secret_from_text(resp.text[:500], self.api_key)
                raise LLMProviderError(f"gemini HTTP {resp.status_code}: {body}")
            data = resp.json()
        except httpx.HTTPError as exc:
            msg = redact_secret_from_text(str(exc), self.api_key)
            raise LLMProviderError(f"gemini network error: {msg}") from exc
        finally:
            if owns_client:
                await client.aclose()

        latency_ms = int((time.perf_counter() - t0) * 1000)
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
            model=request.model,
            provider_name=self.provider_name,
        )


def _call_fixture_safely(fn: Callable[..., Any], context: dict[str, Any]) -> Any:
    """Invoke a mock fixture function passing only kwargs accepted by its signature."""
    sig = inspect.signature(fn)
    accepts_var_kw = any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
    )
    if accepts_var_kw:
        return fn(**context)

    filtered: dict[str, Any] = {}
    for name, param in sig.parameters.items():
        if name in context:
            filtered[name] = context[name]
        elif param.default is inspect.Parameter.empty:
            # Map common alias keys when fixture parameter names vary slightly
            alias_map: dict[str, tuple[str, ...]] = {
                "paper": ("paper_json",),
                "paper_json": ("paper",),
                "answer_key": ("answer_key_json",),
                "answer_key_json": ("answer_key",),
                "metrics": ("deterministic_metrics",),
                "deterministic_metrics": ("metrics",),
                "variant": ("seed_index", "paper_index", "index"),
                "index": ("variant", "seed_index"),
                "as_of_date": ("cluster_date", "date"),
                "date": ("as_of_date", "cluster_date"),
                "essay": ("essay_text",),
                "essay_text": ("essay",),
                "mode": ("difficulty_mode",),
                "difficulty_mode": ("mode",),
            }
            for alias in alias_map.get(name, ()):
                if alias in context:
                    filtered[name] = context[alias]
                    break
    return fn(**filtered)


class MockProvider(BaseLLMProvider):
    """Deterministic zero-cost local provider backed by HK JRE pack mock fixtures."""

    def __init__(self, provider_name: str = "Mock (Local Dev)") -> None:
        self.provider_name = provider_name

    async def complete(self, request: LLMRequest) -> LLMResponse:
        t0 = time.perf_counter()
        from app.packs.hk_jre import mock_fixtures

        stage_map: dict[str, str] = {
            "fast_screen": "get_mock_clusters",
            "blueprint": "get_mock_blueprint",
            "paper_draft": "get_mock_paper",
            "answer_key": "get_mock_answer_key",
            "grader": "get_mock_grading_report",
        }
        fn_name = stage_map.get(request.stage)
        if fn_name and hasattr(mock_fixtures, fn_name):
            fn = getattr(mock_fixtures, fn_name)
            ctx = dict(request.context)
            if request.stage == "fast_screen":
                ctx.setdefault("articles", [])
                ctx.setdefault("as_of_date", "")
            elif request.stage == "paper_draft":
                bp = ctx.get("blueprint")
                if isinstance(bp, dict) and "variant" in bp and "variant" not in ctx:
                    ctx["variant"] = bp["variant"]
                if "topic_hint" not in ctx:
                    cn_t = ctx.get("cn_topic") if isinstance(ctx.get("cn_topic"), dict) else {}
                    en_t = ctx.get("en_topic") if isinstance(ctx.get("en_topic"), dict) else {}
                    hint = " ".join(
                        str(v)
                        for v in (
                            cn_t.get("title_zh", ""),
                            cn_t.get("tension_archetype", ""),
                            en_t.get("title_en", ""),
                        )
                        if v
                    ).strip()
                    if hint:
                        ctx["topic_hint"] = hint
            result = _call_fixture_safely(fn, ctx)
            if isinstance(result, BaseModel):
                payload_obj: Any = result.model_dump()
            else:
                payload_obj = result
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

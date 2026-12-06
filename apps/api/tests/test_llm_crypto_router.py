"""Unit tests for LLM secret encryption/masking, provider HTTP adapters, and LLMRouter."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.byok import BYOKConfig
from app.config import Settings
from app.db.models import LLMProviderConfig, LLMRoutingConfig, LLMUsageLog
from app.llm.crypto import decrypt_secret, encrypt_secret, mask_api_key, mask_encrypted_key
from app.llm.providers import (
    AnthropicProvider,
    BaseLLMProvider,
    GeminiProvider,
    MockProvider,
    OpenAICompatibleProvider,
)
from app.llm.router import LLMRouter, estimate_cost_usd, extract_json_payload
from app.llm.types import LLMProviderError, LLMRequest, LLMResponse


def test_fernet_encrypt_decrypt_and_masking(test_settings: Settings) -> None:
    raw = "sk-live-secret-token-9876543210"
    encrypted = encrypt_secret(raw, settings=test_settings)
    assert encrypted != raw
    assert raw not in encrypted
    assert decrypt_secret(encrypted, settings=test_settings) == raw

    masked = mask_api_key(raw)
    assert masked == "sk-...3210"
    assert raw not in masked

    assert mask_api_key("short") == "****"
    assert mask_api_key("") is None
    assert mask_api_key(None) is None
    assert mask_encrypted_key(encrypted, settings=test_settings) == "sk-...3210"
    assert mask_encrypted_key("corrupted-ciphertext", settings=test_settings) == "****"


def test_extract_json_payload_variants() -> None:
    assert extract_json_payload('{"a": 1}') == {"a": 1}
    assert extract_json_payload('```json\n{"a": 2}\n```') == {"a": 2}
    assert extract_json_payload('Here is the result:\n{"score": 88}\nDone.') == {"score": 88}
    assert extract_json_payload('```json\n[{"id": 1}]\n```') == [{"id": 1}]


def test_cost_estimation() -> None:
    assert estimate_cost_usd("mock-jre-v1", 1000, 1000) == 0.0
    cost = estimate_cost_usd("gpt-4o", 1_000_000, 1_000_000)
    assert cost > 0.0


@pytest.mark.asyncio
async def test_openai_compatible_provider_http_contract() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"ok": true}'}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 45},
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OpenAICompatibleProvider(
        base_url="https://api.example.test/v1",
        api_key="sk-test-openai-1234",
        provider_name="openai-test",
        http_client=client,
    )
    resp = await provider.complete(
        LLMRequest(
            stage="fast_screen",
            system_prompt="Return JSON",
            user_prompt="Hello",
            model="gpt-4o-mini",
        )
    )
    await client.aclose()

    assert captured["url"] == "https://api.example.test/v1/chat/completions"
    assert captured["auth"] == "Bearer sk-test-openai-1234"
    assert captured["body"]["model"] == "gpt-4o-mini"
    assert resp.content == '{"ok": true}'
    assert resp.prompt_tokens == 120
    assert resp.completion_tokens == 45


@pytest.mark.asyncio
async def test_anthropic_provider_http_contract() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key"] = request.headers.get("x-api-key")
        captured["version"] = request.headers.get("anthropic-version")
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": '{"verdict": "strong"}'}],
                "usage": {"input_tokens": 200, "output_tokens": 80},
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = AnthropicProvider(
        api_key="sk-ant-test-9999",
        http_client=client,
    )
    resp = await provider.complete(
        LLMRequest(
            stage="grader",
            system_prompt="Grade strictly",
            user_prompt="Essay",
            model="claude-3-5-sonnet-latest",
        )
    )
    await client.aclose()

    assert captured["url"].endswith("/v1/messages")
    assert captured["api_key"] == "sk-ant-test-9999"
    assert captured["version"] == "2023-06-01"
    assert resp.content == '{"verdict": "strong"}'
    assert resp.prompt_tokens == 200
    assert resp.completion_tokens == 80


@pytest.mark.asyncio
async def test_gemini_provider_http_contract() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["key_header"] = request.headers.get("x-goog-api-key")
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": '{"score": 91}'}]}}],
                "usageMetadata": {"promptTokenCount": 150, "candidatesTokenCount": 60},
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = GeminiProvider(api_key="AIza-test-key-7777", http_client=client)
    resp = await provider.complete(
        LLMRequest(
            stage="blueprint",
            system_prompt="Plan exam",
            user_prompt="Topic",
            model="gemini-2.5-pro",
        )
    )
    await client.aclose()

    assert "models/gemini-2.5-pro:generateContent" in captured["url"]
    assert "AIza-test-key-7777" not in captured["url"]
    assert captured["key_header"] == "AIza-test-key-7777"
    assert resp.content == '{"score": 91}'
    assert resp.prompt_tokens == 150
    assert resp.completion_tokens == 60


@pytest.mark.asyncio
async def test_mock_provider_connection_test() -> None:
    provider = MockProvider()
    ok, latency_ms, msg = await provider.test_connection("mock-jre-v1")
    assert ok is True
    assert latency_ms >= 0
    assert "mock" in msg.lower()


class _SamplePayload(BaseModel):
    title: str
    score: int


class _FlakyProvider(BaseLLMProvider):
    """Returns invalid JSON once, then valid schema-compliant JSON on retry."""

    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.calls: list[LLMRequest] = []

    async def complete(self, request: LLMRequest) -> LLMResponse:
        self.calls.append(request)
        text = self.responses.pop(0)
        return LLMResponse(
            content=text,
            prompt_tokens=100,
            completion_tokens=50,
            latency_ms=12,
            model=request.model,
            provider_name="flaky-test",
        )


@pytest.mark.asyncio
async def test_router_schema_repair_retry_and_usage_logging(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    provider_row = LLMProviderConfig(
        name="Mock Local",
        provider_type="mock",
        models_json=["mock-jre-v1"],
        is_enabled=True,
    )
    db_session.add(provider_row)
    await db_session.flush()
    db_session.add(
        LLMRoutingConfig(
            stage="fast_screen",
            provider_id=provider_row.id,
            model_name="mock-jre-v1",
            temperature=0.2,
            max_tokens=1024,
        )
    )
    await db_session.commit()

    flaky = _FlakyProvider(['{"title": "missing score"}', '{"title": "Valid", "score": 85}'])
    router = LLMRouter(db_session, settings=test_settings, provider_override=flaky)

    parsed, resp = await router.complete_json(
        stage="fast_screen",
        system_prompt="Return JSON",
        user_prompt="Analyze",
        response_model=_SamplePayload,
    )
    assert isinstance(parsed, _SamplePayload)
    assert parsed.title == "Valid"
    assert parsed.score == 85
    assert len(flaky.calls) == 2
    assert "repair" in flaky.calls[1].user_prompt.lower() or "error" in flaky.calls[1].user_prompt.lower()

    logs = (await db_session.execute(select(LLMUsageLog))).scalars().all()
    assert len(logs) == 2
    assert logs[0].status == "schema_retry"
    assert logs[1].status == "ok"
    assert logs[1].is_byok is False


@pytest.mark.asyncio
async def test_router_byok_never_persists_secret_even_on_error(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    secret_key = "sk-byok-must-never-be-logged-999999"

    def fail_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text=f"Invalid API key: {secret_key}")

    client = httpx.AsyncClient(transport=httpx.MockTransport(fail_handler))
    router = LLMRouter(db_session, settings=test_settings, http_client=client)
    byok = BYOKConfig(provider="openai", model="gpt-4o", api_key=secret_key)

    with pytest.raises(LLMProviderError) as exc:
        await router.complete_json(
            stage="grader",
            system_prompt="sys",
            user_prompt="usr",
            byok=byok,
        )
    await client.aclose()

    assert secret_key not in str(exc.value)
    logs = (await db_session.execute(select(LLMUsageLog))).scalars().all()
    assert len(logs) == 1
    assert logs[0].is_byok is True
    assert logs[0].status == "error"
    assert secret_key not in (logs[0].error_message or "")


class _LargeSchemaPayload(BaseModel):
    """Schema exceeding 2500 JSON chars to assert full un-truncated injection on attempts 1 and 2."""

    alpha_policy_context_description_field: str
    beta_policy_context_description_field: str
    gamma_policy_context_description_field: str
    delta_policy_context_description_field: str
    epsilon_policy_context_description_field: str
    zeta_policy_context_description_field: str
    eta_policy_context_description_field: str
    theta_policy_context_description_field: str
    iota_policy_context_description_field: str
    kappa_policy_context_description_field: str
    lambda_policy_context_description_field: str
    mu_policy_context_description_field: str
    nu_policy_context_description_field: str
    xi_policy_context_description_field: str
    omicron_policy_context_description_field: str
    pi_policy_context_description_field: str
    rho_policy_context_description_field: str
    sigma_policy_context_description_field: str
    tau_policy_context_description_field: str
    upsilon_policy_context_description_field: str
    phi_policy_context_description_field: str
    chi_policy_context_description_field: str
    psi_policy_context_description_field: str
    omega_final_sentinel_key_must_not_be_truncated: str


@pytest.mark.asyncio
async def test_router_injects_full_schema_on_attempt_1_and_retry_without_truncation(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    provider_row = LLMProviderConfig(
        name="Mock Local Schema",
        provider_type="mock",
        models_json=["mock-jre-v1"],
        is_enabled=True,
    )
    db_session.add(provider_row)
    await db_session.flush()
    db_session.add(
        LLMRoutingConfig(
            stage="paper_draft",
            provider_id=provider_row.id,
            model_name="mock-jre-v1",
            temperature=0.3,
            max_tokens=4096,
        )
    )
    await db_session.commit()

    full_schema = _LargeSchemaPayload.model_json_schema()
    compact_schema = json.dumps(full_schema, ensure_ascii=False, separators=(",", ":"))
    assert len(compact_schema) > 2500

    valid_data = {name: "ok" for name in _LargeSchemaPayload.model_fields}
    flaky = _FlakyProvider(['{"incomplete": true}', json.dumps(valid_data)])
    router = LLMRouter(db_session, settings=test_settings, provider_override=flaky)

    parsed, _ = await router.complete_json(
        stage="paper_draft",
        system_prompt="Return strict JSON.",
        user_prompt="Generate payload.",
        response_model=_LargeSchemaPayload,
    )
    assert isinstance(parsed, _LargeSchemaPayload)
    assert len(flaky.calls) == 2
    # Attempt 1 MUST contain the full schema including the final sentinel key
    assert compact_schema in flaky.calls[0].user_prompt
    assert "omega_final_sentinel_key_must_not_be_truncated" in flaky.calls[0].user_prompt
    # Attempt 2 repair prompt MUST also contain the full un-truncated schema
    assert compact_schema in flaky.calls[1].user_prompt
    assert "omega_final_sentinel_key_must_not_be_truncated" in flaky.calls[1].user_prompt


@pytest.mark.asyncio
async def test_router_injects_raw_response_schema_when_no_response_model(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    provider_row = LLMProviderConfig(
        name="Mock Local RawSchema",
        provider_type="mock",
        models_json=["mock-jre-v1"],
        is_enabled=True,
    )
    db_session.add(provider_row)
    await db_session.flush()
    db_session.add(
        LLMRoutingConfig(
            stage="blueprint",
            provider_id=provider_row.id,
            model_name="mock-jre-v1",
            temperature=0.3,
            max_tokens=2048,
        )
    )
    await db_session.commit()

    raw_schema = {
        "type": "object",
        "required": ["difficulty_mode", "chinese_blueprint"],
        "properties": {"difficulty_mode": {"type": "string"}},
    }
    flaky = _FlakyProvider(['{"difficulty_mode": "realistic", "chinese_blueprint": {}}'])
    router = LLMRouter(db_session, settings=test_settings, provider_override=flaky)

    parsed, _ = await router.complete_json(
        stage="blueprint",
        system_prompt="Plan",
        user_prompt="Create blueprint",
        response_schema=raw_schema,
    )
    assert parsed["difficulty_mode"] == "realistic"
    compact = json.dumps(raw_schema, ensure_ascii=False, separators=(",", ":"))
    assert compact in flaky.calls[0].user_prompt


@pytest.mark.asyncio
async def test_provider_redacts_secret_before_truncation_and_blocks_gemini_path_injection() -> None:
    secret = "sk-tail-secret-beyond-500-chars-987654"
    long_error_body = ("x" * 600) + f" leaked={secret} " + ("y" * 100)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text=long_error_body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleProvider(
            api_key=secret,
            base_url="https://api.openai.com/v1",
            http_client=client,
        )
        with pytest.raises(LLMProviderError) as exc:
            await provider.complete(
                LLMRequest(stage="grader", system_prompt="s", user_prompt="u", model="gpt-4o")
            )
        assert secret not in str(exc.value)

        # Also test secret spanning the 500-char boundary (485..523) where naive [:500] leaks secret prefix
        boundary_body = ("z" * 485) + secret
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda _r: httpx.Response(500, text=boundary_body))
        ) as client2:
            provider2 = AnthropicProvider(api_key=secret, http_client=client2)
            with pytest.raises(LLMProviderError) as exc2:
                await provider2.complete(
                    LLMRequest(stage="grader", system_prompt="s", user_prompt="u", model="claude-3-5-sonnet-latest")
                )
            assert secret[:12] not in str(exc2.value)
            assert "***REDACTED***" in str(exc2.value)

        # Gemini rejects path injection in model name
        gemini = GeminiProvider(api_key="AIza-test", http_client=client)
        with pytest.raises(LLMProviderError, match="[Ii]nvalid model"):
            await gemini.complete(
                LLMRequest(
                    stage="blueprint",
                    system_prompt="s",
                    user_prompt="u",
                    model="../files/secret?key=1",
                )
            )


@pytest.mark.asyncio
async def test_router_decrypt_failure_raises_clean_provider_error(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    provider_row = LLMProviderConfig(
        name="Corrupt Key Provider",
        provider_type="openai",
        base_url="https://api.openai.com/v1",
        api_key_encrypted="not-valid-fernet-token",
        models_json=["gpt-4o"],
        is_enabled=True,
    )
    db_session.add(provider_row)
    await db_session.flush()
    db_session.add(
        LLMRoutingConfig(
            stage="grader",
            provider_id=provider_row.id,
            model_name="gpt-4o",
            temperature=0.2,
            max_tokens=1024,
        )
    )
    await db_session.commit()

    router = LLMRouter(db_session, settings=test_settings)
    with pytest.raises(LLMProviderError, match="decrypt|ENCRYPTION_KEY"):
        await router.complete_json(stage="grader", system_prompt="s", user_prompt="u")


@pytest.mark.asyncio
async def test_resolved_route_redacts_secret_in_repr(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    secret = "sk-route-secret-11223344"
    router = LLMRouter(db_session, settings=test_settings)
    byok = BYOKConfig(provider="openai", model="gpt-4o", api_key=secret)
    resolved = await router._resolve_route(stage="grader", byok=byok)
    assert resolved.provider_name == "byok:openai"
    assert resolved.model_name == "gpt-4o"
    assert secret not in repr(resolved)


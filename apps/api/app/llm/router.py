"""Stage-aware LLMRouter with BYOK override, JSON/Pydantic validation retry, and usage logging."""

from __future__ import annotations

import json
import re
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.byok import BYOKConfig
from app.config import Settings, get_settings
from app.db.models import LLMRoutingConfig, LLMUsageLog
from app.llm.crypto import decrypt_secret, redact_secret_from_text
from app.llm.providers import BaseLLMProvider, build_provider
from app.llm.types import STAGE_DEFAULTS, LLMProviderError, LLMRequest, LLMResponse

TModel = TypeVar("TModel", bound=BaseModel)

# Approximate USD per 1M tokens (input, output) for usage ledger cost estimates.
_MODEL_PRICING_PER_MILLION: list[tuple[str, tuple[float, float]]] = [
    ("mock", (0.0, 0.0)),
    ("gpt-4o-mini", (0.15, 0.60)),
    ("gpt-4o", (2.50, 10.00)),
    ("gpt-4.1-mini", (0.40, 1.60)),
    ("gpt-4.1", (2.00, 8.00)),
    ("claude-3-5-haiku", (0.80, 4.00)),
    ("claude-3-5-sonnet", (3.00, 15.00)),
    ("claude-3-7-sonnet", (3.00, 15.00)),
    ("claude-sonnet-4", (3.00, 15.00)),
    ("gemini-2.5-flash", (0.15, 0.60)),
    ("gemini-2.0-flash", (0.10, 0.40)),
    ("gemini-2.5-pro", (1.25, 10.00)),
    ("deepseek-chat", (0.27, 1.10)),
    ("deepseek-reasoner", (0.55, 2.19)),
]

_CODE_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


def estimate_cost_usd(
    model_name: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> float:
    """Compute a rough USD token cost estimate for the usage ledger."""
    lower = (model_name or "").lower()
    in_rate, out_rate = (1.0, 3.0)
    for prefix, rates in _MODEL_PRICING_PER_MILLION:
        if prefix in lower:
            in_rate, out_rate = rates
            break
    cost = (prompt_tokens * in_rate + completion_tokens * out_rate) / 1_000_000.0
    return round(cost, 6)


def extract_json_payload(raw_text: str) -> Any:
    """Extract and parse JSON from raw LLM output (handling markdown code fences or prose)."""
    text = (raw_text or "").strip()
    if not text:
        raise json.JSONDecodeError("Empty response text", "", 0)

    # 1. Direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 2. Markdown code fence
    fence_match = _CODE_FENCE_RE.search(text)
    if fence_match:
        try:
            return json.loads(fence_match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # 3. Scan for outermost JSON object or array
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = text.find(open_ch)
        end = text.rfind(close_ch)
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                continue

    raise json.JSONDecodeError("Could not extract valid JSON from LLM response.", text, 0)


class LLMRouter:
    """Routes stage requests to configured providers (or BYOK), validates JSON, and logs usage."""

    def __init__(
        self,
        db: AsyncSession,
        settings: Settings | None = None,
        http_client: httpx.AsyncClient | None = None,
        provider_override: BaseLLMProvider | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self._http_client = http_client
        self._provider_override = provider_override

    async def _resolve_route(
        self,
        stage: str,
        byok: BYOKConfig | None = None,
    ) -> tuple[BaseLLMProvider, str, str, float, int, bool, str]:
        """Return (provider, provider_name, model_name, temperature, max_tokens, is_byok, secret)."""
        default_temp, default_max = STAGE_DEFAULTS.get(stage, (0.3, 4096))

        if byok is not None:
            provider_name = f"byok:{byok.provider}"
            provider = self._provider_override or build_provider(
                provider_type=byok.provider,
                api_key=byok.api_key,
                base_url=byok.base_url,
                provider_name=provider_name,
                http_client=self._http_client,
            )
            return (
                provider,
                provider_name,
                byok.model,
                default_temp,
                default_max,
                True,
                byok.api_key,
            )

        stmt = (
            select(LLMRoutingConfig)
            .options(selectinload(LLMRoutingConfig.provider))
            .where(LLMRoutingConfig.stage == stage)
        )
        result = await self.db.execute(stmt)
        route = result.scalar_one_or_none()
        if route is None or route.provider is None:
            raise LLMProviderError(f"No LLM route configured for stage '{stage}'.")

        cfg = route.provider
        if not cfg.is_enabled:
            raise LLMProviderError(
                f"LLM provider '{cfg.name}' configured for stage '{stage}' is disabled."
            )

        api_key = ""
        if cfg.api_key_encrypted:
            api_key = decrypt_secret(cfg.api_key_encrypted, settings=self.settings)

        provider = self._provider_override or build_provider(
            provider_type=cfg.provider_type,
            api_key=api_key,
            base_url=cfg.base_url,
            provider_name=cfg.name,
            http_client=self._http_client,
        )
        return (
            provider,
            cfg.name,
            route.model_name,
            route.temperature,
            route.max_tokens,
            False,
            api_key,
        )

    async def _record_usage(
        self,
        *,
        user_id: int | None,
        job_id: int | None,
        stage: str,
        provider_name: str,
        model_name: str,
        is_byok: bool,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: int,
        status: str,
        error_message: str | None = None,
        secret_to_redact: str | None = None,
    ) -> None:
        safe_error = (
            redact_secret_from_text(error_message[:1000], secret_to_redact)
            if error_message
            else None
        )
        cost = 0.0 if is_byok else estimate_cost_usd(model_name, prompt_tokens, completion_tokens)
        log = LLMUsageLog(
            user_id=user_id,
            job_id=job_id,
            stage=stage,
            provider_name=provider_name,
            model_name=model_name,
            is_byok=is_byok,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost_usd=cost,
            latency_ms=latency_ms,
            status=status,
            error_message=safe_error,
        )
        self.db.add(log)
        await self.db.commit()

    async def complete_json(
        self,
        *,
        stage: str,
        system_prompt: str,
        user_prompt: str,
        response_model: type[TModel] | None = None,
        byok: BYOKConfig | None = None,
        user_id: int | None = None,
        job_id: int | None = None,
        context: dict[str, Any] | None = None,
        temperature_override: float | None = None,
        max_tokens_override: int | None = None,
    ) -> tuple[Any, LLMResponse]:
        """Execute a stage LLM call, parse/validate JSON (with 1 auto-repair retry), and log."""
        (
            provider,
            provider_name,
            model_name,
            temperature,
            max_tokens,
            is_byok,
            secret,
        ) = await self._resolve_route(stage=stage, byok=byok)

        temp = temperature_override if temperature_override is not None else temperature
        mtok = max_tokens_override if max_tokens_override is not None else max_tokens
        current_prompt = user_prompt

        for attempt in range(2):
            req = LLMRequest(
                stage=stage,
                system_prompt=system_prompt,
                user_prompt=current_prompt,
                model=model_name,
                temperature=temp,
                max_tokens=mtok,
                json_mode=True,
                context=context or {},
            )
            try:
                resp = await provider.complete(req)
            except Exception as exc:
                safe_msg = redact_secret_from_text(str(exc), secret)
                await self._record_usage(
                    user_id=user_id,
                    job_id=job_id,
                    stage=stage,
                    provider_name=provider_name,
                    model_name=model_name,
                    is_byok=is_byok,
                    prompt_tokens=0,
                    completion_tokens=0,
                    latency_ms=0,
                    status="error",
                    error_message=safe_msg,
                    secret_to_redact=secret,
                )
                raise LLMProviderError(safe_msg) from exc

            try:
                parsed = extract_json_payload(resp.content)
                validated: Any = (
                    response_model.model_validate(parsed)
                    if response_model is not None
                    else parsed
                )
            except (json.JSONDecodeError, ValidationError) as parse_err:
                err_text = str(parse_err)[:800]
                is_last = attempt == 1
                await self._record_usage(
                    user_id=user_id,
                    job_id=job_id,
                    stage=stage,
                    provider_name=provider_name,
                    model_name=resp.model or model_name,
                    is_byok=is_byok,
                    prompt_tokens=resp.prompt_tokens,
                    completion_tokens=resp.completion_tokens,
                    latency_ms=resp.latency_ms,
                    status="error" if is_last else "schema_retry",
                    error_message=err_text,
                    secret_to_redact=secret,
                )
                if is_last:
                    raise LLMProviderError(
                        f"LLM output for stage '{stage}' failed schema validation after retry: "
                        f"{err_text}"
                    ) from parse_err

                schema_hint = ""
                if response_model is not None:
                    schema_hint = (
                        "\nExpected JSON schema:\n"
                        + json.dumps(response_model.model_json_schema(), ensure_ascii=False)[:2500]
                    )
                current_prompt = (
                    f"{user_prompt}\n\n"
                    f"SCHEMA REPAIR REQUIRED: Your previous response failed JSON/schema validation "
                    f"with error:\n{err_text}\n"
                    f"{schema_hint}\n"
                    "Return ONLY a single strictly valid JSON payload fixing all errors above."
                )
                continue

            await self._record_usage(
                user_id=user_id,
                job_id=job_id,
                stage=stage,
                provider_name=provider_name,
                model_name=resp.model or model_name,
                is_byok=is_byok,
                prompt_tokens=resp.prompt_tokens,
                completion_tokens=resp.completion_tokens,
                latency_ms=resp.latency_ms,
                status="ok",
                secret_to_redact=secret,
            )
            return validated, resp

        raise LLMProviderError(f"Unreachable retry exit in stage '{stage}'.")

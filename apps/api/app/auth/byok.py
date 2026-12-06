"""Request-scoped BYOK (Bring Your Own Key) header parser.

SECURITY INVARIANT: BYOK API keys live strictly in request memory.
They must NEVER be persisted to disk/DB and NEVER written to logs or reprs.
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import HTTPException, Request, status

ALLOWED_BYOK_PROVIDERS = frozenset(
    {"openai", "anthropic", "gemini", "openai_compatible", "mock"}
)

HEADER_PROVIDER = "X-OpenExam-BYOK-Provider"
HEADER_MODEL = "X-OpenExam-BYOK-Model"
HEADER_KEY = "X-OpenExam-BYOK-Key"
HEADER_BASE_URL = "X-OpenExam-BYOK-Base-URL"


@dataclass(frozen=True, slots=True)
class BYOKConfig:
    """Memory-only per-request LLM credentials supplied via HTTP headers."""

    provider: str
    model: str
    api_key: str
    base_url: str | None = None

    def __repr__(self) -> str:
        return (
            f"BYOKConfig(provider={self.provider!r}, model={self.model!r}, "
            f"base_url={self.base_url!r}, api_key='***REDACTED***')"
        )

    def __str__(self) -> str:
        return self.__repr__()


def get_byok_config(request: Request) -> BYOKConfig | None:
    """Parse optional BYOK credentials from incoming HTTP request headers."""
    provider = (request.headers.get(HEADER_PROVIDER) or "").strip().lower()
    model = (request.headers.get(HEADER_MODEL) or "").strip()
    api_key = (request.headers.get(HEADER_KEY) or "").strip()
    base_url = (request.headers.get(HEADER_BASE_URL) or "").strip() or None

    if not provider and not model and not api_key and not base_url:
        return None

    if provider not in ALLOWED_BYOK_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid {HEADER_PROVIDER} header. Expected one of: "
                f"{', '.join(sorted(ALLOWED_BYOK_PROVIDERS))}."
            ),
        )

    if provider == "mock":
        return BYOKConfig(
            provider="mock",
            model=model or "mock-jre-v1",
            api_key="",
            base_url=None,
        )

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{HEADER_KEY} header is required when using BYOK provider '{provider}'.",
        )

    if not model:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{HEADER_MODEL} header is required when using BYOK provider '{provider}'.",
        )

    if provider == "openai_compatible" and not base_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{HEADER_BASE_URL} header is required for 'openai_compatible' BYOK provider.",
        )

    return BYOKConfig(
        provider=provider,
        model=model,
        api_key=api_key,
        base_url=base_url,
    )

"""Shared types and exceptions for OpenExam LLM orchestration."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

LLMStage = Literal["fast_screen", "blueprint", "paper_draft", "answer_key", "grader"]

VALID_STAGES: tuple[LLMStage, ...] = (
    "fast_screen",
    "blueprint",
    "paper_draft",
    "answer_key",
    "grader",
)

STAGE_DEFAULTS: dict[str, tuple[float, int]] = {
    "fast_screen": (0.2, 2048),
    "blueprint": (0.3, 3072),
    "paper_draft": (0.4, 8192),
    "answer_key": (0.3, 6144),
    "grader": (0.2, 4096),
}


class LLMRequest(BaseModel):
    stage: str
    system_prompt: str
    user_prompt: str
    model: str
    temperature: float = 0.3
    max_tokens: int = 4096
    json_mode: bool = True
    context: dict[str, Any] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    content: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    model: str = ""
    provider_name: str = ""
    raw_response: dict[str, Any] | None = None


class LLMProviderError(Exception):
    """Raised when an LLM provider call fails or produces invalid output."""

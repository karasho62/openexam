"""ExamPack protocol and shared exam-agnostic core contracts."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, Field


class SourceSeed(BaseModel):
    name: str
    url: str
    source_type: str = "rss"
    language: str = "zh-HK"
    category: str = "media"
    is_enabled: bool = True


class TensionArchetype(BaseModel):
    id: str
    name_zh: str
    name_en: str
    tension: str
    values: str
    common_pitfall: str


class PromptSpec(BaseModel):
    system_prompt: str
    user_prompt: str
    stage: str
    response_schema: dict[str, Any] = Field(default_factory=dict)


class VerificationCheck(BaseModel):
    check_id: str
    category: str  # math | table | structure | compliance | language
    passed: bool
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class VerificationReport(BaseModel):
    passed: bool
    checks: list[VerificationCheck] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class PackMetadata(BaseModel):
    pack_id: str
    name: str
    description: str
    version: str
    languages: list[str]
    modes: list[str]
    taxonomy: list[TensionArchetype]
    default_duration_minutes: int = 180


class ExamPack(ABC):
    """Abstract base contract implemented by every OpenExam plugin pack."""

    pack_id: str
    name: str
    description: str
    version: str
    languages: list[str]
    modes: list[str]
    default_duration_minutes: int = 180

    @abstractmethod
    def get_default_sources(self) -> list[SourceSeed]:
        ...

    @abstractmethod
    def get_taxonomy(self) -> list[TensionArchetype]:
        ...

    def get_metadata(self) -> PackMetadata:
        return PackMetadata(
            pack_id=self.pack_id,
            name=self.name,
            description=self.description,
            version=self.version,
            languages=self.languages,
            modes=self.modes,
            taxonomy=self.get_taxonomy(),
            default_duration_minutes=self.default_duration_minutes,
        )

    @abstractmethod
    def build_cluster_prompt(self, articles: list[dict[str, Any]], as_of_date: str) -> PromptSpec:
        ...

    @abstractmethod
    def build_blueprint_prompt(
        self,
        cn_topic: dict[str, Any],
        en_topic: dict[str, Any],
        difficulty_mode: str,
        as_of_date: str,
    ) -> PromptSpec:
        ...

    @abstractmethod
    def build_paper_prompt(
        self,
        blueprint: dict[str, Any],
        difficulty_mode: str,
        as_of_date: str,
        repair_errors: list[str] | None = None,
    ) -> PromptSpec:
        ...

    @abstractmethod
    def verify_paper(self, paper_json: dict[str, Any], difficulty_mode: str) -> VerificationReport:
        ...

    @abstractmethod
    def build_answer_key_prompt(
        self,
        paper_json: dict[str, Any],
        blueprint: dict[str, Any],
        difficulty_mode: str,
    ) -> PromptSpec:
        ...

    @abstractmethod
    def build_grading_prompt(
        self,
        paper_json: dict[str, Any],
        answer_key_json: dict[str, Any],
        question_key: str,
        essay_text: str,
        difficulty_mode: str,
    ) -> PromptSpec:
        ...

    @abstractmethod
    def compute_deterministic_essay_metrics(
        self, question_key: str, essay_text: str
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    def render_pdf_html(
        self,
        paper_code: str,
        paper_json: dict[str, Any],
        answer_key_json: dict[str, Any],
        verification_report: dict[str, Any],
        include_answers: bool = False,
    ) -> str:
        ...

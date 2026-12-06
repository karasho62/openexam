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
    code_token: str = "EXAM"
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

    def cluster_schema_model(self) -> type[BaseModel] | None:
        return None

    def blueprint_schema_model(self) -> type[BaseModel] | None:
        return None

    def paper_schema_model(self) -> type[BaseModel] | None:
        return None

    def answer_key_schema_model(self) -> type[BaseModel] | None:
        return None

    def grading_schema_model(self) -> type[BaseModel] | None:
        return None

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

    def verify_answer_key(
        self, paper_json: dict[str, Any], answer_key_json: dict[str, Any]
    ) -> VerificationReport:
        """Deterministically verify that the generated answer key aligns with the paper."""
        _ = (paper_json, answer_key_json)
        return VerificationReport(passed=True, checks=[], errors=[], warnings=[])

    def classify_articles_fallback(self, articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Deterministic pack-specific clustering fallback when the fast_screen LLM is unavailable."""
        if not articles:
            return []
        taxonomy = self.get_taxonomy()
        default_arch = taxonomy[0].id if taxonomy else "general"
        lead = articles[0]
        lead_title = str(lead.get("title") or "Policy Topic").strip()
        combined_summary = " ".join(
            str(a.get("summary") or a.get("title") or "").strip() for a in articles[:3]
        ).strip()[:600]
        return [
            {
                "title_zh": lead_title[:280],
                "title_en": f"Policy Focus: {lead_title[:200]}",
                "tension_archetype": default_arch,
                "policy_summary": combined_summary or lead_title,
                "stakeholders": ["General Public", "Government", "Industry Stakeholders"],
                "source_article_ids": [
                    int(a["id"]) for a in articles if a.get("id") is not None
                ],
                "score": min(92, 72 + len(articles) * 3),
            }
        ]

    def mock_stage_response(self, stage: str, context: dict[str, Any]) -> dict[str, Any]:
        """Return a deterministic mock payload for a given LLM pipeline stage."""
        _ = context
        return {"status": "ok", "stage": stage}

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

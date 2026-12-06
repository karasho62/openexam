"""HKJREPack implementation of the OpenExam ExamPack plugin protocol."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from pydantic import BaseModel

from app.packs.base import (
    ExamPack,
    PromptSpec,
    SourceSeed,
    TensionArchetype,
    VerificationReport,
)
from app.packs.hk_jre.mock_fixtures import (
    get_mock_answer_key,
    get_mock_blueprint,
    get_mock_clusters,
    get_mock_grading_report,
    get_mock_paper,
)
from app.packs.hk_jre.prompts import (
    build_answer_key_prompt,
    build_blueprint_prompt,
    build_cluster_prompt,
    build_grading_prompt,
    build_paper_prompt,
)
from app.packs.hk_jre.schemas import (
    ClusterListPayload,
    JREAnswerKeyPayload,
    JREGradingReport,
    JREPaperPayload,
    PaperBlueprintPayload,
)
from app.packs.hk_jre.sources import HK_JRE_DEFAULT_SOURCES
from app.packs.hk_jre.taxonomy import HK_JRE_TAXONOMY, cluster_hk_jre_articles_fallback
from app.packs.hk_jre.verifier import (
    compute_jre_essay_metrics,
    verify_jre_answer_key,
    verify_jre_paper,
)

_TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


class HKJREPack(ExamPack):
    """Official Hong Kong Joint Recruitment Examination (JRE) ExamPack plugin."""

    pack_id = "hk-jre"
    code_token = "JRE"
    name = "Hong Kong JRE (Joint Recruitment Examination)"
    description = (
        "Bilingual Hong Kong civil-service policy & multi-file case study exam pack featuring "
        "17 verified HK RSS sources, 6 policy tension archetypes, deterministic AST arithmetic/table "
        "verification, non-unique stance rubric grading, and official-style print PDFs."
    )
    version = "1.0.0"
    languages = ["zh-HK", "en"]
    modes = ["realistic", "foundation"]
    default_duration_minutes = 180

    def __init__(self) -> None:
        self._jinja_env = Environment(
            loader=FileSystemLoader(str(_TEMPLATES_DIR)),
            autoescape=select_autoescape(enabled_extensions=("html", "xml")),
        )

    def get_default_sources(self) -> list[SourceSeed]:
        return [src.model_copy() for src in HK_JRE_DEFAULT_SOURCES]

    def get_taxonomy(self) -> list[TensionArchetype]:
        return [item.model_copy() for item in HK_JRE_TAXONOMY]

    def cluster_schema_model(self) -> type[BaseModel] | None:
        return ClusterListPayload

    def blueprint_schema_model(self) -> type[BaseModel] | None:
        return PaperBlueprintPayload

    def paper_schema_model(self) -> type[BaseModel] | None:
        return JREPaperPayload

    def answer_key_schema_model(self) -> type[BaseModel] | None:
        return JREAnswerKeyPayload

    def grading_schema_model(self) -> type[BaseModel] | None:
        return JREGradingReport

    def build_cluster_prompt(
        self, articles: list[dict[str, Any]], as_of_date: str
    ) -> PromptSpec:
        return build_cluster_prompt(articles=articles, as_of_date=as_of_date)

    def build_blueprint_prompt(
        self,
        cn_topic: dict[str, Any],
        en_topic: dict[str, Any],
        difficulty_mode: str,
        as_of_date: str,
    ) -> PromptSpec:
        return build_blueprint_prompt(
            cn_topic=cn_topic,
            en_topic=en_topic,
            difficulty_mode=difficulty_mode,
            as_of_date=as_of_date,
        )

    def build_paper_prompt(
        self,
        blueprint: dict[str, Any],
        difficulty_mode: str,
        as_of_date: str,
        repair_errors: list[str] | None = None,
    ) -> PromptSpec:
        return build_paper_prompt(
            blueprint=blueprint,
            difficulty_mode=difficulty_mode,
            as_of_date=as_of_date,
            repair_errors=repair_errors,
        )

    def verify_paper(
        self, paper_json: dict[str, Any], difficulty_mode: str
    ) -> VerificationReport:
        return verify_jre_paper(paper_json=paper_json, difficulty_mode=difficulty_mode)

    def verify_answer_key(
        self, paper_json: dict[str, Any], answer_key_json: dict[str, Any]
    ) -> VerificationReport:
        return verify_jre_answer_key(paper_json=paper_json, answer_key_json=answer_key_json)

    def classify_articles_fallback(self, articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return cluster_hk_jre_articles_fallback(articles)

    def mock_stage_response(self, stage: str, context: dict[str, Any]) -> dict[str, Any]:
        if stage == "fast_screen":
            return get_mock_clusters(
                articles=list(context.get("articles") or []),
                as_of_date=str(context.get("as_of_date") or ""),
            )
        if stage == "blueprint":
            return get_mock_blueprint(
                cn_topic=dict(context.get("cn_topic") or {}),
                en_topic=dict(context.get("en_topic") or {}),
                difficulty_mode=str(context.get("difficulty_mode") or "realistic"),
                as_of_date=str(context.get("as_of_date") or ""),
                variant=int(context.get("variant") or 0),
            )
        if stage == "paper_draft":
            bp = context.get("blueprint")
            variant = int(context.get("variant") or 0)
            topic_hint: str | None = context.get("topic_hint")
            if isinstance(bp, dict) and "variant" in bp and bp["variant"] is not None:
                variant = int(bp["variant"])
            elif not topic_hint:
                cn_t = context.get("cn_topic") if isinstance(context.get("cn_topic"), dict) else {}
                hint = " ".join(
                    str(v)
                    for v in (cn_t.get("title_zh", ""), cn_t.get("tension_archetype", ""))
                    if v
                ).strip()
                if hint:
                    topic_hint = hint
            return get_mock_paper(
                difficulty_mode=str(context.get("difficulty_mode") or "realistic"),
                as_of_date=context.get("as_of_date"),
                topic_hint=topic_hint,
                variant=variant,
            )
        if stage == "answer_key":
            return get_mock_answer_key(
                difficulty_mode=str(context.get("difficulty_mode") or "realistic"),
                paper_json=context.get("paper_json") or context.get("paper"),
            )
        if stage == "grader":
            return get_mock_grading_report(
                question_key=str(context.get("question_key") or "cn"),
                essay_text=str(context.get("essay_text") or ""),
                paper_json=dict(context.get("paper_json") or {}),
                deterministic_metrics=dict(context.get("deterministic_metrics") or {}),
            )
        return {"status": "ok", "stage": stage}

    def build_answer_key_prompt(
        self,
        paper_json: dict[str, Any],
        blueprint: dict[str, Any],
        difficulty_mode: str,
    ) -> PromptSpec:
        return build_answer_key_prompt(
            paper_json=paper_json,
            blueprint=blueprint,
            difficulty_mode=difficulty_mode,
        )

    def build_grading_prompt(
        self,
        paper_json: dict[str, Any],
        answer_key_json: dict[str, Any],
        question_key: str,
        essay_text: str,
        difficulty_mode: str,
    ) -> PromptSpec:
        metrics = self.compute_deterministic_essay_metrics(question_key, essay_text)
        return build_grading_prompt(
            paper_json=paper_json,
            answer_key_json=answer_key_json,
            question_key=question_key,
            essay_text=essay_text,
            difficulty_mode=difficulty_mode,
            deterministic_metrics=metrics,
        )

    def compute_deterministic_essay_metrics(
        self, question_key: str, essay_text: str
    ) -> dict[str, Any]:
        return compute_jre_essay_metrics(question_key=question_key, essay_text=essay_text)

    def render_pdf_html(
        self,
        paper_code: str,
        paper_json: dict[str, Any],
        answer_key_json: dict[str, Any],
        verification_report: dict[str, Any],
        include_answers: bool = False,
    ) -> str:
        template = self._jinja_env.get_template("jre_paper.html")
        checks = verification_report.get("checks", []) if isinstance(verification_report, dict) else []
        total_check_count = len(checks)
        passed_check_count = sum(1 for c in checks if isinstance(c, dict) and c.get("passed"))
        math_check_count = sum(
            1
            for c in checks
            if isinstance(c, dict) and c.get("category") in {"math", "table"} and c.get("passed")
        )
        return template.render(
            paper_code=paper_code,
            paper=paper_json,
            answer_key=answer_key_json if include_answers else None,
            verification_report=verification_report or {},
            include_answers=include_answers,
            total_check_count=total_check_count,
            passed_check_count=passed_check_count,
            math_check_count=math_check_count,
        )

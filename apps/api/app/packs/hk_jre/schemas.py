"""Authoritative Pydantic schemas for Hong Kong JRE papers, answer keys, traps, and grading."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ClusterItemPayload(BaseModel):
    title_zh: str
    title_en: str
    tension_archetype: str
    policy_summary: str
    stakeholders: list[str] = Field(default_factory=list)
    source_article_ids: list[int] = Field(default_factory=list)
    score: int = Field(default=75, ge=0, le=100)


class ClusterListPayload(BaseModel):
    as_of_date: str = ""
    clusters: list[ClusterItemPayload] = Field(default_factory=list)


class PaperBlueprintPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    difficulty_mode: str = "realistic"
    as_of_date: str = ""
    variant: int | None = None
    chinese_blueprint: dict[str, Any]
    english_blueprint: dict[str, Any]


class SourceAttribution(BaseModel):
    title: str
    publisher: str
    url: str = ""
    published_date: str = ""


class StructuredTable(BaseModel):
    table_id: str
    title: str
    is_fictional: bool = True
    unit_note: str = ""
    columns: list[str]
    rows: list[list[str | int | float]]
    # Optional deterministic total row check: map of column_index -> expected total
    sum_check_columns: list[int] = Field(default_factory=list)
    total_row_index: int | None = None
    # Optional ratio check: numerator_col / denominator_col * 100 == target_col
    ratio_checks: list[dict[str, int | float | str]] = Field(default_factory=list)


class MathAssertion(BaseModel):
    assertion_id: str
    description: str
    expression: str  # Safe arithmetic expression evaluated via AST, e.g. "1760 / 7573 * 100"
    expected: float = Field(..., allow_inf_nan=False)
    tolerance: float = Field(default=0.25, ge=0.0, le=1.0, allow_inf_nan=False)


class PlantedTrap(BaseModel):
    trap_id: str
    trap_type: Literal[
        "denominator_mix",
        "overlap_double_count",
        "cashflow_timing",
        "statutory_power",
        "non_distinct_measures",
        "non_representative_sample",
        "incentive_distortion",
        "scope_time_mismatch",
    ]
    title: str
    embedded_location: str
    common_mistake: str
    expected_insight: str


class FrameworkScaffold(BaseModel):
    """EO Classroom-inspired structural scaffold shown in foundation mode and optional hints."""

    five_layer_outline: list[str]
    pros_cons_dimensions: dict[str, list[str]]  # Economic, Social, Cultural, Environmental
    recommendation_toolkit: list[str]
    public_consensus_note: str
    useful_connectors: list[str]


class ChinesePolicyQuestion(BaseModel):
    question_number: int = 1
    title: str
    tension_archetype: str
    as_of_date: str
    real_policy_background: str
    real_facts_table: StructuredTable | None = None
    real_sources: list[SourceAttribution] = Field(default_factory=list)
    fictional_disclaimer: str = "以下數據為虛構，只供題目練習用途，並非官方統計。"
    fictional_tables: list[StructuredTable] = Field(default_factory=list)
    scope_notes: str  # 口徑提示
    role: str
    proposal_summary: str
    sub_tasks: list[str]  # (a), (b), (c)
    planted_traps: list[PlantedTrap] = Field(default_factory=list)
    math_assertions: list[MathAssertion] = Field(default_factory=list)
    framework_scaffold: FrameworkScaffold | None = None


class EnglishDataFile(BaseModel):
    file_label: str  # e.g. "File A", "File B"
    title: str
    is_fictional: bool = True
    content_paragraphs: list[str]
    tables: list[StructuredTable] = Field(default_factory=list)


class EnglishCaseQuestion(BaseModel):
    question_number: int = 2
    title: str
    tension_archetype: str
    as_of_date: str
    city_or_bureau_context: str
    scenario: str
    task: str
    data_files: list[EnglishDataFile]
    real_sources: list[SourceAttribution] = Field(default_factory=list)
    planted_traps: list[PlantedTrap] = Field(default_factory=list)
    math_assertions: list[MathAssertion] = Field(default_factory=list)
    framework_scaffold: FrameworkScaffold | None = None


class JREPaperPayload(BaseModel):
    pack_id: str = "hk-jre"
    difficulty_mode: Literal["realistic", "foundation"] = "realistic"
    duration_minutes: int = 180
    exam_instructions_zh: list[str] = Field(
        default_factory=lambda: [
            "本模擬卷共 2 題（中文政策論述題及英文個案分析題各一），全部試題均須作答，限時 3 小時。",
            "請按題目要求界定核心問題與數據口徑，權衡主要持份者利弊與最強反方，並提出具法定依據及執行條件的建議。",
            "題內明確標示為虛構之數據僅供練習用途，請勿自行捏造未提供之統計數字。",
        ]
    )
    chinese_question: ChinesePolicyQuestion
    english_question: EnglishCaseQuestion


class QuestionAnswerKey(BaseModel):
    recommended_stance_summary: str
    non_unique_stance_note: str
    model_essay_paragraphs: list[str]
    alternative_stance_outline: list[str]
    marking_analysis_sections: list[dict[str, str]]  # [{"heading": "...", "content": "..."}]
    trap_resolutions: list[dict[str, str]]  # [{"trap_id": "...", "resolution": "..."}]


class JREAnswerKeyPayload(BaseModel):
    chinese_key: QuestionAnswerKey
    english_key: QuestionAnswerKey


class ParagraphCritique(BaseModel):
    paragraph_index: int
    excerpt: str
    rating: Literal["strong", "improvable", "flaw"]
    diagnosis: str
    rewrite_suggestion: str


class RubricDimensionScore(BaseModel):
    dimension_id: str
    name: str
    score: float  # 0-10
    comment: str


class EOStyleGuardrailCheck(BaseModel):
    check_name: str
    passed: bool
    note: str


class TrapCheckResult(BaseModel):
    trap_id: str
    title: str
    status: Literal["handled", "partially_handled", "missed", "fell_into_trap"]
    evidence: str


class JREGradingReport(BaseModel):
    question_key: Literal["cn", "en"]
    overall_score: float  # 0-100
    band: Literal["A (Strong Interview)", "B (Pass / Competitive)", "C (Borderline)", "D (Below Pass)"]
    detected_stance: str
    executive_summary: str
    rubric_dimensions: list[RubricDimensionScore]
    eo_guardrails: list[EOStyleGuardrailCheck]
    trap_results: list[TrapCheckResult]
    paragraph_critiques: list[ParagraphCritique]
    deterministic_metrics: dict[str, int | float | list[str]]
    next_practice_actions: list[str]

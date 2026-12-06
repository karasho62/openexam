"""Clean-room prompt builders for all 5 LLM stages of the Hong Kong JRE Exam Pack."""

from __future__ import annotations

import json
from typing import Any

from app.packs.base import PromptSpec
from app.packs.hk_jre.schemas import (
    JREAnswerKeyPayload,
    JREGradingReport,
    JREPaperPayload,
)
from app.packs.hk_jre.taxonomy import (
    EO_GUARDRAILS,
    FIVE_LAYER_OUTLINE_EN,
    FIVE_LAYER_OUTLINE_ZH,
    FOUR_DIMENSION_ANALYSIS,
    HK_JRE_TAXONOMY,
    RUBRIC_DIMENSIONS,
    SEVEN_RECOMMENDATION_TOOLKIT,
)


def _format_taxonomy_reference() -> str:
    lines = []
    for item in HK_JRE_TAXONOMY:
        lines.append(
            f"- {item.id} ({item.name_zh} / {item.name_en}): {item.tension} | Common pitfall: {item.common_pitfall}"
        )
    return "\n".join(lines)


def build_cluster_prompt(articles: list[dict[str, Any]], as_of_date: str) -> PromptSpec:
    """Stage 1 (fast_screen): Group raw HK news items into high-tension JRE policy clusters."""
    compact_articles = [
        {
            "id": a.get("id"),
            "title": str(a.get("title", ""))[:240],
            "summary": str(a.get("summary", ""))[:420],
            "language": a.get("language", ""),
            "publisher": a.get("publisher", a.get("source_name", "")),
            "url": a.get("url", ""),
            "published_at": str(a.get("published_at", "")),
        }
        for a in articles[:60]
    ]

    system_prompt = (
        "You are a senior Hong Kong public-policy analyst curating topics for the Hong Kong "
        "Joint Recruitment Examination (JRE).\n"
        "STRICT COPYRIGHT & ACCURACY RULES:\n"
        "1. Synthesise policy tensions in your own words; NEVER reproduce full copyrighted news articles.\n"
        "2. Cite only real article IDs and metadata supplied in the input.\n"
        "3. Map every cluster to exactly one of the 6 official JRE Tension Archetypes:\n"
        f"{_format_taxonomy_reference()}\n"
        "4. Score exam-worthiness (0–100) based on genuine trade-off depth, multi-stakeholder conflict, "
        "fiscal/statutory complexity, and suitability for both Chinese policy essays and English multi-file cases.\n"
        "Return strict JSON with keys: as_of_date, clusters (list of objects with title_zh, title_en, "
        "tension_archetype, policy_summary, stakeholders, source_article_ids, score)."
    )

    user_prompt = (
        f"As-of Date: {as_of_date}\n"
        "Cluster the following Hong Kong news headlines/summaries into 4 to 6 distinct high-tension "
        "JRE policy topics (covering diverse archetypes where possible):\n\n"
        f"{json.dumps(compact_articles, ensure_ascii=False, indent=2)}"
    )

    return PromptSpec(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        stage="fast_screen",
        response_schema={
            "type": "object",
            "required": ["as_of_date", "clusters"],
            "properties": {
                "as_of_date": {"type": "string"},
                "clusters": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": [
                            "title_zh",
                            "title_en",
                            "tension_archetype",
                            "policy_summary",
                            "stakeholders",
                            "source_article_ids",
                            "score",
                        ],
                    },
                },
            },
        },
    )


def build_blueprint_prompt(
    cn_topic: dict[str, Any],
    en_topic: dict[str, Any],
    difficulty_mode: str,
    as_of_date: str,
) -> PromptSpec:
    """Stage 2 (blueprint): Design a paired CN + EN JRE exam blueprint with traps & math plan."""
    mode_guidance = (
        "REALISTIC mode: Design a high-rigour modern JRE paper with >= 2 distinct analytical traps per "
        "question (choosing from denominator_mix, overlap_double_count, cashflow_timing, statutory_power, "
        "non_distinct_measures, non_representative_sample, incentive_distortion, scope_time_mismatch), "
        ">= 3 structured Data Files for English, and >= 2 verifiable arithmetic assertions per question."
        if difficulty_mode == "realistic"
        else "FOUNDATION mode: Retain clean data separation and realistic HK policy context, pair each "
        "question with an explicit 5-layer essay scaffold, 4-dimension (Economic/Social/Cultural/Environmental) "
        "prompt guide, and 7-recommendation toolkit hints."
    )

    system_prompt = (
        "You are a Chief Examiner designing a clean-room Hong Kong JRE mock examination blueprint.\n"
        "CORE INVARIANTS:\n"
        "- Never copy past commercial mock papers or copyrighted articles.\n"
        "- Clearly separate real Hong Kong policy context (dated, attributed) from explicitly labelled "
        "fictional practice datasets.\n"
        "- Design every quantitative table and math check so column sums and row ratios are 100% exact.\n"
        "- Ensure both Support and Oppose (or Option A vs Option B) have defensible arguments "
        "(Non-Unique Stance Fairness).\n"
        f"- {mode_guidance}\n"
        "Return strict JSON containing: difficulty_mode, as_of_date, chinese_blueprint, english_blueprint."
    )

    user_prompt = (
        f"As-of Date: {as_of_date}\n"
        f"Difficulty Mode: {difficulty_mode}\n\n"
        f"Chinese Question Seed Cluster:\n{json.dumps(cn_topic, ensure_ascii=False, indent=2)}\n\n"
        f"English Case Study Seed Cluster:\n{json.dumps(en_topic, ensure_ascii=False, indent=2)}\n\n"
        "Produce a structured blueprint detailing real policy anchors, fictional table schemas & exact "
        "planned arithmetic totals/ratios, planted traps, sub-tasks, and competing options."
    )

    return PromptSpec(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        stage="blueprint",
        response_schema={
            "type": "object",
            "required": [
                "difficulty_mode",
                "as_of_date",
                "chinese_blueprint",
                "english_blueprint",
            ],
        },
    )


def build_paper_prompt(
    blueprint: dict[str, Any],
    difficulty_mode: str,
    as_of_date: str,
    repair_errors: list[str] | None = None,
) -> PromptSpec:
    """Stage 3 (paper_draft): Draft a complete JREPaperPayload JSON (supports deterministic repair mode)."""
    paper_schema = JREPaperPayload.model_json_schema()

    repair_block = ""
    if repair_errors:
        formatted_errors = "\n".join(f"- {err}" for err in repair_errors)
        repair_block = (
            "\n\n=== DETERMINISTIC VERIFICATION REPAIR MODE ===\n"
            "Your previous draft failed automated verification with the following exact errors:\n"
            f"{formatted_errors}\n"
            "Fix EVERY listed error (recompute exact column sums, row ratio percentages, safe AST "
            "math_assertions expressions using only + - * / min max abs round, Traditional Chinese "
            "compliance, fictional disclaimers, or missing scaffolds/traps) while preserving the "
            "policy topic and scenario integrity.\n"
        )

    foundation_note = (
        ""
        if difficulty_mode == "realistic"
        else (
            "\nFOUNDATION MODE REQUIREMENT: Populate `framework_scaffold` on BOTH `chinese_question` "
            "and `english_question` using clean-room executive policy structure:\n"
            f"- 5-Layer Outline (ZH): {FIVE_LAYER_OUTLINE_ZH}\n"
            f"- 5-Layer Outline (EN): {FIVE_LAYER_OUTLINE_EN}\n"
            f"- 4 Dimensions: {list(FOUR_DIMENSION_ANALYSIS.keys())}\n"
            f"- 7 Recommendation Toolkit options: {[r['name_en'] for r in SEVEN_RECOMMENDATION_TOOLKIT]}\n"
        )
    )

    system_prompt = (
        "You are an expert Hong Kong JRE paper author producing strict JSON conforming to `JREPaperPayload`.\n"
        "MANDATORY DETERMINISTIC QUALITY GATES:\n"
        "1. Chinese Question MUST be written strictly in formal Hong Kong Traditional Chinese (ZERO Simplified characters).\n"
        "2. Whenever `fictional_tables` is non-empty, include an explicit Traditional Chinese fictional disclaimer "
        "in `fictional_disclaimer` and mark each fictional table `is_fictional: true`.\n"
        "3. Chinese Question MUST have >= 3 sub-tasks ((a), (b), (c)) and explicit `scope_notes` (口徑提示).\n"
        "4. English Question MUST have >= 3 Data Files in realistic mode (>= 1 in foundation mode), each with "
        "explicit `is_fictional` boolean matching all nested tables.\n"
        "5. Every `StructuredTable` with `total_row_index` and `sum_check_columns` MUST sum exactly; every "
        "`ratio_checks` entry (`numerator_col`, `denominator_col`, `target_col`, `scale`) MUST hold to within 0.25.\n"
        "6. Every `MathAssertion.expression` MUST use ONLY numeric literals, +, -, *, /, and min/max/abs/round.\n"
        "7. Realistic mode requires >= 2 planted traps with >= 2 distinct `trap_type` values AND >= 2 verified "
        "`math_assertions` in BOTH Chinese and English questions.\n"
        f"{foundation_note}"
        "Output ONLY valid JSON matching the schema — no markdown fences or commentary."
    )

    user_prompt = (
        f"As-of Date: {as_of_date}\n"
        f"Difficulty Mode: {difficulty_mode}\n\n"
        f"Approved Blueprint:\n{json.dumps(blueprint, ensure_ascii=False, indent=2)}"
        f"{repair_block}"
    )

    return PromptSpec(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        stage="paper_draft",
        response_schema=paper_schema,
    )


def build_answer_key_prompt(
    paper_json: dict[str, Any],
    blueprint: dict[str, Any],
    difficulty_mode: str,
) -> PromptSpec:
    """Stage 4 (answer_key): Generate bilingual model essays, dual-stance outlines, and trap resolutions."""
    ak_schema = JREAnswerKeyPayload.model_json_schema()

    system_prompt = (
        "You are a Chief Examiner authoring official-standard Hong Kong JRE model essays and marking guides.\n"
        "NON-NEGOTIABLE STANDARDS:\n"
        "1. NON-UNIQUE STANCE FAIRNESS: Explicitly state in `non_unique_stance_note` that either major stance "
        "can earn Band A provided it handles all denominators, statutory constraints, and steelmanned objections.\n"
        "2. EXACT MATH CONSISTENCY: Quote ONLY numbers that appear in the paper or follow directly from its "
        "verified `math_assertions`. Never introduce unverified external statistics.\n"
        "3. STEELMANNING & STATUTORY ACCURACY: Address the strongest counterargument squarely and verify "
        "departmental statutory authority, fiscal rollover rules, and administrative feasibility.\n"
        "4. CLEAN-ROOM EO WRITING DISCIPLINE: Write the Chinese model essay in crisp, formal HK Traditional "
        "Chinese (zero Cantonese colloquialisms, clear 5-layer flow) and the English model essay in concise, "
        "objective civil-service English (average sentence length <= 22 words, no informal 'you/your').\n"
        "5. Provide a concrete resolution for EVERY `trap_id` in `planted_traps`.\n"
        "Output ONLY strict JSON matching `JREAnswerKeyPayload`."
    )

    user_prompt = (
        f"Difficulty Mode: {difficulty_mode}\n\n"
        f"Verified Exam Paper JSON:\n{json.dumps(paper_json, ensure_ascii=False, indent=2)}\n\n"
        f"Blueprint Reference:\n{json.dumps(blueprint, ensure_ascii=False, indent=2)}\n\n"
        "Generate `chinese_key` and `english_key` with full multi-paragraph model essays, alternative stance "
        "outlines, examiner marking analysis sections, and trap-by-trap resolutions."
    )

    return PromptSpec(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        stage="answer_key",
        response_schema=ak_schema,
    )


def build_grading_prompt(
    paper_json: dict[str, Any],
    answer_key_json: dict[str, Any],
    question_key: str,
    essay_text: str,
    difficulty_mode: str,
    deterministic_metrics: dict[str, Any] | None = None,
) -> PromptSpec:
    """Stage 5 (grader): Grade a candidate's CN or EN essay with rubric, EO guardrails, and inline rewrites."""
    grading_schema = JREGradingReport.model_json_schema()
    q_field = "chinese_question" if question_key == "cn" else "english_question"
    ak_field = "chinese_key" if question_key == "cn" else "english_key"

    question_payload = paper_json.get(q_field, {})
    key_payload = answer_key_json.get(ak_field, {})

    rubric_lines = "\n".join(
        f"- {r['dimension_id']} ({r['name']} / {r['zh_name']}): score 0–10"
        for r in RUBRIC_DIMENSIONS
    )
    guardrail_lines = "\n".join(
        f"- {g['check_name']}: {g['description']}" for g in EO_GUARDRAILS
    )

    system_prompt = (
        "You are an impartial Hong Kong JRE Senior Marking Examiner grading a candidate's response.\n"
        "MANDATORY FAIRNESS & GRADING PRINCIPLES:\n"
        "1. NON-UNIQUE STANCE FAIRNESS: NEVER penalise a candidate for taking a stance different from the "
        "model essay (Support vs Oppose, Option 1 vs Option 2). Grade strictly on analytical rigour, "
        "denominator precision, steelmanning, statutory/fiscal feasibility, and civil-service prose.\n"
        "2. SCORE ALL 6 MODERN POLICY RUBRIC DIMENSIONS (0–10 each):\n"
        f"{rubric_lines}\n"
        "3. EVALUATE ALL 4 EO CIVIL-SERVICE WRITING GUARDRAILS:\n"
        f"{guardrail_lines}\n"
        "4. TRAP HIT CHECKLIST: For EVERY `planted_traps` item in the question, classify whether the "
        "candidate `handled`, `partially_handled`, `missed`, or `fell_into_trap`, citing direct evidence.\n"
        "5. PARAGRAPH-BY-PARAGRAPH INLINE CRITIQUES: Critique each substantive paragraph (`paragraph_index` "
        "starting at 0) with an exact short excerpt, rating (`strong`/`improvable`/`flaw`), concise diagnosis, "
        "and a concrete, ready-to-use rewrite suggestion in the same language as the essay.\n"
        "6. Incorporate the deterministic prose metrics provided (e.g., Cantonese colloquialisms, simplified "
        "characters, 300-char grid pages, EN sentence length, second-person pronouns) faithfully.\n"
        "Output ONLY strict JSON matching `JREGradingReport`."
    )

    user_prompt = (
        f"Question Key: {question_key} | Difficulty Mode: {difficulty_mode}\n\n"
        f"Question Prompt & Traps:\n{json.dumps(question_payload, ensure_ascii=False, indent=2)}\n\n"
        f"Reference Marking Key:\n{json.dumps(key_payload, ensure_ascii=False, indent=2)}\n\n"
        f"Deterministic Essay Metrics:\n{json.dumps(deterministic_metrics or {}, ensure_ascii=False, indent=2)}\n\n"
        f"Candidate Essay:\n\"\"\"\n{essay_text}\n\"\"\""
    )

    return PromptSpec(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        stage="grader",
        response_schema=grading_schema,
    )

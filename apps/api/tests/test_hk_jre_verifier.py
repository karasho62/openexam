"""Unit tests for HK JRE sources, taxonomy, deterministic verifier, prompts, fixtures, and pack."""

from __future__ import annotations

import copy

import pytest

from app.packs import register_builtin_packs, registry
from app.packs.hk_jre.mock_fixtures import (
    get_mock_answer_key,
    get_mock_blueprint,
    get_mock_clusters,
    get_mock_grading_report,
    get_mock_paper,
)
from app.packs.hk_jre.pack import HKJREPack
from app.packs.hk_jre.prompts import (
    build_answer_key_prompt,
    build_blueprint_prompt,
    build_cluster_prompt,
    build_grading_prompt,
    build_paper_prompt,
)
from app.packs.hk_jre.schemas import (
    JREAnswerKeyPayload,
    JREGradingReport,
    JREPaperPayload,
)
from app.packs.hk_jre.sources import HK_JRE_DEFAULT_SOURCES
from app.packs.hk_jre.taxonomy import (
    CANTONESE_COLLOQUIALISMS,
    FIVE_LAYER_OUTLINE_EN,
    FIVE_LAYER_OUTLINE_ZH,
    FOUR_DIMENSION_ANALYSIS,
    HK_JRE_TAXONOMY,
    SEVEN_RECOMMENDATION_TOOLKIT,
)
from app.packs.hk_jre.verifier import (
    compute_jre_essay_metrics,
    parse_numeric_cell,
    safe_eval_arithmetic,
    verify_jre_paper,
)


class TestSourcesAndTaxonomy:
    def test_default_sources_contains_all_17_verified_feeds(self) -> None:
        assert len(HK_JRE_DEFAULT_SOURCES) == 17
        urls = [s.url for s in HK_JRE_DEFAULT_SOURCES]
        assert len(set(urls)) == 17
        assert all(s.source_type == "rss" and s.is_enabled for s in HK_JRE_DEFAULT_SOURCES)
        assert "https://www.info.gov.hk/gia/rss/general_zh.xml" in urls
        assert "https://www.info.gov.hk/gia/rss/general_en.xml" in urls
        assert "https://www.news.gov.hk/tc/common/html/ticker.rss.xml" in urls
        assert "https://www.news.gov.hk/en/common/html/ticker.rss.xml" in urls
        assert "https://www.news.gov.hk/tc/common/html/topstories.rss.xml" in urls
        assert "https://www.news.gov.hk/en/common/html/topstories.rss.xml" in urls
        assert "https://rthk.hk/rthk/news/rss/c_expressnews_clocal.xml" in urls
        assert "https://rthk.hk/rthk/news/rss/e_expressnews_elocal.xml" in urls
        assert "https://rthk.hk/rthk/news/rss/c_expressnews_cfinance.xml" in urls
        assert "https://rthk.hk/rthk/news/rss/e_expressnews_efinance.xml" in urls
        assert "https://www.scmp.com/rss/2/feed" in urls
        assert "https://www.scmp.com/rss/92/feed" in urls
        assert "https://news.mingpao.com/rss/pns/s00001.xml" in urls
        assert "https://news.mingpao.com/rss/pns/s00002.xml" in urls
        assert "https://news.mingpao.com/rss/ins/s00001.xml" in urls
        assert "https://news.mingpao.com/rss/pns/s00004.xml" in urls
        assert "https://news.mingpao.com/rss/pns/s00003.xml" in urls

        categories = {s.category for s in HK_JRE_DEFAULT_SOURCES}
        assert categories == {"gov", "public", "media", "editorial"}
        languages = {s.language for s in HK_JRE_DEFAULT_SOURCES}
        assert languages == {"zh-HK", "en"}

    def test_taxonomy_and_framework_constants(self) -> None:
        archetype_ids = [a.id for a in HK_JRE_TAXONOMY]
        assert archetype_ids == [
            "welfare_distribution",
            "economy_industry",
            "regulation_freedom",
            "resources_environment",
            "social_consensus",
            "tech_new_economy",
        ]
        assert len(FIVE_LAYER_OUTLINE_ZH) == 5
        assert len(FIVE_LAYER_OUTLINE_EN) == 5
        assert set(FOUR_DIMENSION_ANALYSIS.keys()) == {
            "Economic",
            "Social",
            "Cultural",
            "Environmental",
        }
        assert len(SEVEN_RECOMMENDATION_TOOLKIT) == 7
        for token in ("唔", "啲", "喺", "佢", "乜", "嘅", "咁", "冇", "嘢"):
            assert token in CANTONESE_COLLOQUIALISMS


class TestSafeArithmeticEvaluator:
    @pytest.mark.parametrize(
        ("expr", "expected"),
        [
            ("1 + 2 * 3", 7.0),
            ("(1480 + 1620) / 6500 * 100", 47.69230769230769),
            ("-2000 + 500", -1500.0),
            ("+42.5 - 2.5", 40.0),
            ("min(10, 4, 7)", 4.0),
            ("max(10, 4, 7)", 10.0),
            ("abs(-90.5)", 90.5),
            ("round(1760 / 7573 * 100, 2)", 23.24),
            ("round(3.6)", 4.0),
        ],
    )
    def test_valid_arithmetic_expressions(self, expr: str, expected: float) -> None:
        assert safe_eval_arithmetic(expr) == pytest.approx(expected, rel=1e-6)

    @pytest.mark.parametrize(
        "malicious_expr",
        [
            "__import__('os').system('echo pwned')",
            "open('/etc/passwd').read()",
            "(1).__class__.__base__.__subclasses__()",
            "eval('1+1')",
            "x + 1",
            "'hello'",
            "True + 1",
            "[1, 2][0]",
            "2 ** 100",
            "1 / 0",
            "",
            "   ",
            "min()",
            "round(1.234, ndigits=2)",
            "abs(1, 2)",
        ],
    )
    def test_rejects_unsafe_or_invalid_expressions(self, malicious_expr: str) -> None:
        with pytest.raises(ValueError):
            safe_eval_arithmetic(malicious_expr)


class TestNumericCellParser:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            (1200, 1200.0),
            (4.5, 4.5),
            ("12,000", 12000.0),
            ("-2,000", -2000.0),
            ("(2,000)", -2000.0),
            ("27.1%", 27.1),
            ("HK$4.5m", 4_500_000.0),
            ("HK$500k", 500_000.0),
            ("-HK$90m", -90_000_000.0),
            ("HK$12,500", 12_500.0),
            ("N/A", None),
            ("—", None),
            ("Grade A", None),
        ],
    )
    def test_parse_numeric_cell_formats(
        self, raw: str | int | float, expected: float | None
    ) -> None:
        result = parse_numeric_cell(raw)
        if expected is None:
            assert result is None
        else:
            assert result == pytest.approx(expected, rel=1e-6)


class TestMockFixturesAndDeterministicVerifier:
    @pytest.mark.parametrize("variant", [0, 1])
    @pytest.mark.parametrize("mode", ["realistic", "foundation"])
    def test_all_mock_papers_pass_verification_with_zero_errors(
        self, variant: int, mode: str
    ) -> None:
        paper = get_mock_paper(difficulty_mode=mode, as_of_date="2026-12-06", variant=variant)
        parsed = JREPaperPayload.model_validate(paper)
        assert parsed.difficulty_mode == mode

        report = verify_jre_paper(paper, difficulty_mode=mode)
        assert report.passed is True, f"Errors: {report.errors}"
        assert report.errors == []
        assert len(report.checks) >= 10

    def test_variants_produce_distinct_topics(self) -> None:
        p0 = get_mock_paper(difficulty_mode="realistic", variant=0)
        p1 = get_mock_paper(difficulty_mode="realistic", variant=1)
        assert p0["chinese_question"]["title"] != p1["chinese_question"]["title"]
        assert p0["english_question"]["title"] != p1["english_question"]["title"]

    def test_detects_corrupted_table_sum(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        total_idx = paper["chinese_question"]["fictional_tables"][0]["total_row_index"]
        paper["chinese_question"]["fictional_tables"][0]["rows"][total_idx][1] = "9999"

        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("sum" in err.lower() or "total" in err.lower() for err in report.errors)

    def test_detects_corrupted_ratio_percentage(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        # Corrupt row 0 percentage in EN File B table
        paper["english_question"]["data_files"][1]["tables"][0]["rows"][0][5] = "88.8%"

        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("ratio" in err.lower() for err in report.errors)

    def test_detects_corrupted_math_assertion(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        paper["english_question"]["math_assertions"][0]["expected"] = 99.9

        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("math" in err.lower() or "assertion" in err.lower() for err in report.errors)

    def test_detects_unsafe_math_assertion_expression(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        paper["chinese_question"]["math_assertions"][0]["expression"] = "__import__('os').name"

        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("unsafe" in err.lower() or "invalid" in err.lower() or "expression" in err.lower() for err in report.errors)

    def test_detects_removed_fictional_disclaimer(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        paper["chinese_question"]["fictional_disclaimer"] = ""

        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("disclaimer" in err.lower() or "fictional" in err.lower() for err in report.errors)

    def test_detects_missing_scaffold_in_foundation_mode(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="foundation", variant=0))
        paper["chinese_question"]["framework_scaffold"] = None

        report = verify_jre_paper(paper, difficulty_mode="foundation")
        assert report.passed is False
        assert any("scaffold" in err.lower() for err in report.errors)

    def test_detects_insufficient_distinct_traps_in_realistic_mode(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        # Collapse all CN traps to one trap_type
        for trap in paper["chinese_question"]["planted_traps"]:
            trap["trap_type"] = "denominator_mix"

        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("trap" in err.lower() for err in report.errors)

    def test_detects_simplified_chinese_in_cn_question(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        paper["chinese_question"]["proposal_summary"] += " 这个政策应该发展"

        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("simplified" in err.lower() or "traditional" in err.lower() for err in report.errors)

    def test_detects_too_few_en_data_files_in_realistic_mode(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        paper["english_question"]["data_files"] = paper["english_question"]["data_files"][:2]

        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("data file" in err.lower() for err in report.errors)

    def test_detects_missing_scope_notes_and_insufficient_subtasks(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=1))
        paper["chinese_question"]["scope_notes"] = "   "
        paper["chinese_question"]["sub_tasks"] = ["(a) 僅一項分題"]

        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("scope_notes" in err.lower() for err in report.errors)
        assert any("sub-tasks" in err.lower() for err in report.errors)


class TestDeterministicEssayMetrics:
    def test_chinese_essay_metrics_detects_colloquialisms_simplified_and_pages(self) -> None:
        # Build a realistic 2-paragraph essay of ~310 Chinese chars with Cantonese & simplified tokens
        base_trad = "香港特區政府在制定公共政策時必須平衡經濟效益與社會公義並審慎評估財政承擔能力與法定執行權限" * 6
        essay = f"{base_trad}\n\n但係我覺得唔應該咁做，佢啲數據冇乜用，喺度浪費時間，呢啲嘢嘅安排这个方面们应关注。"

        metrics = compute_jre_essay_metrics("cn", essay)
        assert metrics["paragraph_count"] == 2
        assert metrics["chinese_char_count"] >= 300
        assert metrics["estimated_grid_pages"] == pytest.approx(
            round(metrics["chinese_char_count"] / 300, 2)
        )
        for token in ("唔", "啲", "喺", "佢", "乜", "嘅", "咁", "冇", "嘢"):
            assert token in metrics["cantonese_colloquialisms_detected"]
        assert metrics["cantonese_colloquialism_count"] >= 9
        assert metrics["simplified_char_warning_count"] >= 4
        assert "这" in metrics["simplified_chars_detected"]

    def test_english_essay_metrics_computes_sentence_length_and_pronouns(self) -> None:
        essay = (
            "I recommend Option 2 with targeted safeguards because Option 1 creates a HK$90m Year-1 cash-flow deficit.\n\n"
            "You should note that your bureau must not rely on a non-representative industry poll dominated by large operators "
            "when small owner-operators account for nearly half of peak-hour corridor traffic across the entire harbour network "
            "and face binding warehouse receiving constraints during overnight operating hours."
        )
        metrics = compute_jre_essay_metrics("en", essay)
        assert metrics["paragraph_count"] == 2
        assert metrics["sentence_count"] == 2
        assert metrics["word_count"] > 50
        assert metrics["avg_words_per_sentence"] > 22.0
        assert metrics["first_person_singular_count"] == 1
        assert metrics["second_person_pronoun_count"] == 2
        assert "you" in metrics["flagged_second_person_terms"]
        assert "your" in metrics["flagged_second_person_terms"]


class TestPromptsFixturesAndPackContract:
    def test_mock_pipeline_helpers_match_schemas(self) -> None:
        empty_clusters = get_mock_clusters([], as_of_date="2026-12-06")
        assert len(empty_clusters["clusters"]) == 4

        articles = [
            {"id": 101, "title": "GovHK Climate Target Update", "summary": "Commercial cooling policy"},
            {"id": 102, "title": "Smart Logistics Port Plan", "summary": "Off-peak freight corridors"},
        ]
        clusters = get_mock_clusters(articles, as_of_date="2026-12-06")
        assert len(clusters["clusters"]) >= 2
        linked = {aid for c in clusters["clusters"] for aid in c["source_article_ids"]}
        assert {101, 102}.issubset(linked)

        blueprint = get_mock_blueprint(
            cn_topic=clusters["clusters"][0],
            en_topic=clusters["clusters"][1],
            difficulty_mode="realistic",
            as_of_date="2026-12-06",
        )
        assert blueprint["difficulty_mode"] == "realistic"

        paper = get_mock_paper(difficulty_mode="realistic", as_of_date="2026-12-06", variant=0)
        answer_key = get_mock_answer_key(difficulty_mode="realistic", paper_json=paper)
        parsed_ak = JREAnswerKeyPayload.model_validate(answer_key)
        assert len(parsed_ak.chinese_key.model_essay_paragraphs) >= 4
        assert len(parsed_ak.english_key.model_essay_paragraphs) >= 4

        essay = (
            "I recommend Option 2 paired with verified port-gate manifest matching.\n\n"
            "Option 1 breaches the HK$150m Year-1 cap by HK$90m, and the chamber survey over-represents large 3PLs."
        )
        metrics = compute_jre_essay_metrics("en", essay)
        grading = get_mock_grading_report("en", essay, paper, metrics)
        parsed_grading = JREGradingReport.model_validate(grading)
        assert parsed_grading.question_key == "en"
        assert len(parsed_grading.rubric_dimensions) == 6
        assert len(parsed_grading.eo_guardrails) == 4
        assert len(parsed_grading.paragraph_critiques) >= 2

        # Also verify Variant 1 answer key and CN grading report
        paper_v1 = get_mock_paper(difficulty_mode="foundation", as_of_date="2026-12-06", variant=1)
        ak_v1 = JREAnswerKeyPayload.model_validate(
            get_mock_answer_key(difficulty_mode="foundation", paper_json=paper_v1)
        )
        assert "28,500" in "".join(ak_v1.chinese_key.model_essay_paragraphs)
        assert "13.6%" in "".join(ak_v1.english_key.model_essay_paragraphs)

        cn_essay = "扣除重疊的5,500人後，全港不重複輪候長者為28,500人，且70.0%院舍輪候者屬中重度缺損。\n\n建議結合新界區人手培訓與獨立質素審計。"
        cn_metrics = compute_jre_essay_metrics("cn", cn_essay)
        cn_grading = JREGradingReport.model_validate(
            get_mock_grading_report("cn", cn_essay, paper_v1, cn_metrics)
        )
        assert cn_grading.question_key == "cn"
        assert any(t.status == "handled" for t in cn_grading.trap_results)

    def test_all_prompt_builders_and_repair_mode(self) -> None:
        articles = [{"id": 1, "title": "Test News", "summary": "Policy tension", "url": "https://gov.hk"}]
        p_cluster = build_cluster_prompt(articles, "2026-12-06")
        assert p_cluster.stage == "fast_screen"

        p_bp = build_blueprint_prompt(
            {"title_zh": "商廈冷氣", "tension_archetype": "regulation_freedom"},
            {"title_en": "Freight Reform", "tension_archetype": "economy_industry"},
            "realistic",
            "2026-12-06",
        )
        assert p_bp.stage == "blueprint"

        p_paper = build_paper_prompt(
            {"topic": "demo"},
            "realistic",
            "2026-12-06",
            repair_errors=["Table sum mismatch in col 1"],
        )
        assert p_paper.stage == "paper_draft"
        assert "Table sum mismatch in col 1" in p_paper.user_prompt
        assert p_paper.response_schema

        paper = get_mock_paper(difficulty_mode="realistic", variant=0)
        ak = get_mock_answer_key(difficulty_mode="realistic", paper_json=paper)
        p_ak = build_answer_key_prompt(paper, {"topic": "demo"}, "realistic")
        assert p_ak.stage == "answer_key"

        p_grade = build_grading_prompt(paper, ak, "en", "I recommend Option 2.", "realistic")
        assert p_grade.stage == "grader"
        assert "non-unique" in p_grade.system_prompt.lower() or "stance" in p_grade.system_prompt.lower()

    def test_hk_jre_pack_registers_cleanly(self) -> None:
        register_builtin_packs()
        pack = registry.get("hk-jre")
        assert isinstance(pack, HKJREPack)
        assert pack.code_token == "JRE"
        meta = pack.get_metadata()
        assert meta.pack_id == "hk-jre"
        assert len(meta.taxonomy) == 6
        assert len(pack.get_default_sources()) == 17

    def test_core_modules_have_zero_hk_jre_coupling(self) -> None:
        from pathlib import Path

        app_dir = Path(__file__).resolve().parents[1] / "app"
        for rel_path in (
            "packs/registry.py",
            "pipeline/orchestrator.py",
            "services/grading_service.py",
            "llm/providers.py",
            "crawler/clusterer.py",
            "bootstrap.py",
        ):
            src = (app_dir / rel_path).read_text(encoding="utf-8")
            assert "hk_jre" not in src, f"{rel_path} must not reference hk_jre"
            assert "hk-jre" not in src, f"{rel_path} must not hardcode hk-jre"

    def test_rubric_dimensions_and_eo_guardrails_aligned_with_spec(self) -> None:
        from app.packs.hk_jre.taxonomy import EO_GUARDRAILS, RUBRIC_DIMENSIONS

        dim_ids = [d["dimension_id"] for d in RUBRIC_DIMENSIONS]
        assert len(dim_ids) == 6
        assert "evidence_boundaries" in dim_ids
        assert len(EO_GUARDRAILS) == 4
        guard_text = " ".join(
            f"{g['check_name']} {g['description']}" for g in EO_GUARDRAILS
        ).lower()
        assert "five-layer" in guard_text or "5-layer" in guard_text
        assert "existing policy" in guard_text or "attack" in guard_text


class TestMathGateHardeningAndAnswerKeyVerification:
    def test_math_assertion_rejects_huge_tolerance_and_non_finite(self) -> None:
        from pydantic import ValidationError

        from app.packs.hk_jre.schemas import MathAssertion

        with pytest.raises(ValidationError):
            MathAssertion(assertion_id="bad_tol", description="x", expression="1+1", expected=2.0, tolerance=1e9)
        with pytest.raises(ValidationError):
            MathAssertion(assertion_id="neg_tol", description="x", expression="1+1", expected=2.0, tolerance=-0.1)
        with pytest.raises(ValidationError):
            MathAssertion(assertion_id="nan_exp", description="x", expression="1+1", expected=float("nan"))
        with pytest.raises(ValidationError):
            MathAssertion(assertion_id="inf_exp", description="x", expression="1+1", expected=float("inf"))

    def test_safe_eval_arithmetic_enforces_length_nodes_depth_and_overflow_bounds(self) -> None:
        # Exceeds 512 chars
        with pytest.raises(ValueError):
            safe_eval_arithmetic("1 + " * 200 + "1")
        # Exceeds 128 AST nodes (even within 512 chars)
        with pytest.raises(ValueError):
            safe_eval_arithmetic("+".join(["1"] * 90))
        # Exceeds recursion depth 32
        nested = "(" * 40 + "1" + ")" * 40
        with pytest.raises(ValueError):
            safe_eval_arithmetic(nested)
        # Overflow to inf
        with pytest.raises(ValueError):
            safe_eval_arithmetic("1e308 * 10")
        # round() overflow / extreme ndigits
        with pytest.raises(ValueError):
            safe_eval_arithmetic("round(1e308, -1000)")

    def test_small_table_sum_rejects_half_unit_error_above_half_percent(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        # Inject a small-scale table: rows sum to 7.5, reported total is 8.0 (diff=0.5, 6.25% >> 0.5%)
        paper["chinese_question"]["fictional_tables"].append(
            {
                "table_id": "small_sum_test",
                "title": "小型預算摘要（虛構練習數據）",
                "is_fictional": True,
                "unit_note": "十億元",
                "columns": ["項目", "金額"],
                "rows": [["甲", 3.5], ["乙", 4.0], ["合計", 8.0]],
                "sum_check_columns": [1],
                "total_row_index": 2,
                "ratio_checks": [],
            }
        )
        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("small_sum_test" in err for err in report.errors)

    def test_ratio_check_tolerance_clamped_to_one(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        tbl = paper["english_question"]["data_files"][1]["tables"][0]
        # Corrupt row 0 ratio by 5.0% and try to smuggle tolerance=999
        tbl["rows"][0][5] = "88.8%"
        tbl["ratio_checks"][0]["tolerance"] = 999.0
        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("ratio" in err.lower() for err in report.errors)

    def test_simplified_chinese_detected_inside_tables_and_planted_traps(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        paper["chinese_question"]["fictional_tables"][0]["rows"][0][0] = "甲级写字楼数据"
        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("simplified" in err.lower() or "traditional" in err.lower() for err in report.errors)

        paper2 = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        paper2["chinese_question"]["planted_traps"][0]["common_mistake"] += " 这是一个错误"
        report2 = verify_jre_paper(paper2, difficulty_mode="realistic")
        assert report2.passed is False
        assert any("simplified" in err.lower() or "traditional" in err.lower() for err in report2.errors)

    def test_en_realistic_requires_at_least_one_fictional_data_file_with_tables(self) -> None:
        paper = copy.deepcopy(get_mock_paper(difficulty_mode="realistic", variant=0))
        for df in paper["english_question"]["data_files"]:
            df["is_fictional"] = False
            for tbl in df["tables"]:
                tbl["is_fictional"] = False
        report = verify_jre_paper(paper, difficulty_mode="realistic")
        assert report.passed is False
        assert any("fictional" in err.lower() for err in report.errors)

    def test_verify_jre_answer_key_checks_every_planted_trap_resolution(self) -> None:
        from app.packs.hk_jre.verifier import verify_jre_answer_key

        for variant in (0, 1):
            paper = get_mock_paper(difficulty_mode="realistic", variant=variant)
            ak = get_mock_answer_key(difficulty_mode="realistic", paper_json=paper)
            ok_report = verify_jre_answer_key(paper, ak)
            assert ok_report.passed is True, f"Variant {variant} errors: {ok_report.errors}"

            # Drop one CN trap resolution -> must fail
            ak_missing_cn = copy.deepcopy(ak)
            ak_missing_cn["chinese_key"]["trap_resolutions"] = ak_missing_cn["chinese_key"][
                "trap_resolutions"
            ][1:]
            fail_cn = verify_jre_answer_key(paper, ak_missing_cn)
            assert fail_cn.passed is False
            assert any("trap" in err.lower() for err in fail_cn.errors)

            # Blank out one EN trap resolution text -> must fail
            ak_empty_en = copy.deepcopy(ak)
            ak_empty_en["english_key"]["trap_resolutions"][0]["resolution"] = "   "
            fail_en = verify_jre_answer_key(paper, ak_empty_en)
            assert fail_en.passed is False
            assert any("trap" in err.lower() for err in fail_en.errors)

    def test_cluster_and_blueprint_pydantic_models_validate_mock_outputs(self) -> None:
        from app.packs.hk_jre.schemas import ClusterListPayload, PaperBlueprintPayload

        clusters = get_mock_clusters([], as_of_date="2026-12-06")
        parsed_c = ClusterListPayload.model_validate(clusters)
        assert len(parsed_c.clusters) == 4

        bp = get_mock_blueprint(
            cn_topic=clusters["clusters"][0],
            en_topic=clusters["clusters"][1],
            difficulty_mode="realistic",
            as_of_date="2026-12-06",
        )
        parsed_bp = PaperBlueprintPayload.model_validate(bp)
        assert parsed_bp.difficulty_mode == "realistic"


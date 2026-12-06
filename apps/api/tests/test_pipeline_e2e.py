"""Pipeline orchestration, deterministic verification repair loop, scheduler, grading, and E2E API tests."""

from __future__ import annotations

import ipaddress
import json
from datetime import date
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.byok import BYOKConfig
from app.auth.security import hash_password
from app.config import Settings
from app.db.models import (
    ExamAttempt,
    ExamPaper,
    LLMProviderConfig,
    LLMRoutingConfig,
    PolicyCluster,
    SchedulerSettings,
    User,
)
from app.llm.providers import BaseLLMProvider
from app.llm.router import LLMRouter
from app.llm.types import LLMRequest, LLMResponse
from app.packs.base import (
    ExamPack,
    PromptSpec,
    SourceSeed,
    TensionArchetype,
    VerificationCheck,
    VerificationReport,
)
from app.packs.hk_jre.schemas import (
    ChinesePolicyQuestion,
    EnglishCaseQuestion,
    EnglishDataFile,
    EOStyleGuardrailCheck,
    JREAnswerKeyPayload,
    JREGradingReport,
    JREPaperPayload,
    ParagraphCritique,
    QuestionAnswerKey,
    RubricDimensionScore,
    TrapCheckResult,
)
from app.pipeline.orchestrator import (
    PaperVerificationError,
    generate_paper_code,
    generate_single_paper,
    run_daily_batch,
)
from app.pipeline.scheduler import OpenExamScheduler, validate_cron_expr
from app.services.grading_service import grade_essay


def _make_sample_paper_payload(
    *,
    mode: str = "realistic",
    cn_title: str = "網約車平台規管與傳統的士業轉型",
    en_title: str = "Public Healthcare Fee Revision in Harbour City",
    cn_tension: str = "tech_new_economy",
    en_tension: str = "welfare_distribution",
    valid_flag: bool = True,
) -> dict[str, Any]:
    paper = JREPaperPayload(
        pack_id="hk-jre",
        difficulty_mode=mode,  # type: ignore[arg-type]
        chinese_question=ChinesePolicyQuestion(
            title=cn_title,
            tension_archetype=cn_tension,
            as_of_date="2026-12-06",
            real_policy_background="香港就點對點個人化交通服務進行規管研究。",
            scope_notes="本題所有統計口徑均以本地登記司機及常住乘客為準。" if valid_flag else "BAD_MATH",
            role="你是一名政務主任，須就政策建議撰寫內部評估文件。",
            proposal_summary="分階段為網約車平台發牌並設立的士車隊轉型基金。",
            sub_tasks=["(a) 分析爭議焦點", "(b) 權衡利弊與最強反方", "(c) 提出可行建議"],
        ),
        english_question=EnglishCaseQuestion(
            title=en_title,
            tension_archetype=en_tension,
            as_of_date="2026-12-06",
            city_or_bureau_context="Health & Welfare Bureau of Harbour City",
            scenario="Emergency department utilisation has surged among non-urgent cases.",
            task="Advise the Bureau on fee restructuring and safety-net safeguards.",
            data_files=[
                EnglishDataFile(
                    file_label="File A",
                    title="Utilisation Summary",
                    content_paragraphs=["Non-urgent triage visits rose 18% over 3 years."],
                )
            ],
        ),
    )
    return paper.model_dump()


def _make_sample_answer_key() -> dict[str, Any]:
    key = QuestionAnswerKey(
        recommended_stance_summary="有條件支持分階段落實規管，並設清晰安全網。",
        non_unique_stance_note="考生支持或反對均可獲高分，關鍵在於口徑準確與論證嚴謹。",
        model_essay_paragraphs=["第一段界定問題與核心張力。", "第二段分析利弊及回應最強反方。"],
        alternative_stance_outline=["反方立場：先完成傳統行業升級再開放發牌。"],
        marking_analysis_sections=[{"heading": "核心判分準則", "content": "須準確區分分子與分母口徑。"}],
        trap_resolutions=[{"trap_id": "T1", "resolution": "不可混用全港司機與活躍司機基數。"}],
    )
    return JREAnswerKeyPayload(chinese_key=key, english_key=key).model_dump()


def _make_sample_grading_report(question_key: str = "cn") -> dict[str, Any]:
    return JREGradingReport(
        question_key=question_key,  # type: ignore[arg-type]
        overall_score=78.5,
        band="B (Pass / Competitive)",
        detected_stance="Conditional Support",
        executive_summary="論點清晰並涵蓋主要持份者，建議進一步強化財政與法例執行細節。",
        rubric_dimensions=[
            RubricDimensionScore(dimension_id="analysis", name="Analytical Rigor", score=8.0, comment="Good."),
            RubricDimensionScore(dimension_id="feasibility", name="Statutory Feasibility", score=6.5, comment="Needs ordinance details."),
        ],
        eo_guardrails=[
            EOStyleGuardrailCheck(check_name="Non-unique stance fairness", passed=True, note="Balanced tone."),
        ],
        trap_results=[
            TrapCheckResult(trap_id="T1", title="Denominator mix", status="handled", evidence="Correctly separated bases."),
        ],
        paragraph_critiques=[
            ParagraphCritique(
                paragraph_index=0,
                excerpt="第一段...",
                rating="strong",
                diagnosis="立場明確",
                rewrite_suggestion="可補上法例條文名稱。",
            )
        ],
        deterministic_metrics={"word_count": 10},
        next_practice_actions=["加強具體執行時間表與過渡期評估。"],
    ).model_dump()


class _FakePack(ExamPack):
    """Self-contained ExamPack for deterministic pipeline and repair-loop testing."""

    pack_id = "hk-jre"
    code_token = "JRE"
    name = "Fake HK JRE"
    description = "Test pack"
    version = "0.1.0"
    languages = ["zh-HK", "en"]
    modes = ["realistic", "foundation"]

    def __init__(self) -> None:
        self.verify_calls = 0

    def paper_schema_model(self):  # type: ignore[override]
        return JREPaperPayload

    def answer_key_schema_model(self):  # type: ignore[override]
        return JREAnswerKeyPayload

    def grading_schema_model(self):  # type: ignore[override]
        return JREGradingReport

    def get_default_sources(self) -> list[SourceSeed]:
        return []

    def get_taxonomy(self) -> list[TensionArchetype]:
        return [
            TensionArchetype(
                id="tech_new_economy",
                name_zh="科技與新經濟監管",
                name_en="Tech & New Economy",
                tension="創新 vs 生計",
                values="innovation vs livelihood",
                common_pitfall="ignoring transition",
            ),
            TensionArchetype(
                id="welfare_distribution",
                name_zh="民生與福利分配",
                name_en="Welfare & Distribution",
                tension="公平 vs 效率",
                values="equity vs efficiency",
                common_pitfall="denominator mix",
            ),
            TensionArchetype(
                id="resources_environment",
                name_zh="公共資源與環境",
                name_en="Resources & Environment",
                tension="發展 vs 可持續性",
                values="growth vs sustainability",
                common_pitfall="cashflow timing",
            ),
        ]

    def build_cluster_prompt(self, articles: list[dict[str, Any]], as_of_date: str) -> PromptSpec:
        return PromptSpec(system_prompt="cluster", user_prompt=as_of_date, stage="fast_screen")

    def build_blueprint_prompt(
        self, cn_topic: dict[str, Any], en_topic: dict[str, Any], difficulty_mode: str, as_of_date: str
    ) -> PromptSpec:
        return PromptSpec(
            system_prompt="blueprint",
            user_prompt=json.dumps({"cn": cn_topic, "en": en_topic, "mode": difficulty_mode}),
            stage="blueprint",
        )

    def build_paper_prompt(
        self,
        blueprint: dict[str, Any],
        difficulty_mode: str,
        as_of_date: str,
        repair_errors: list[str] | None = None,
    ) -> PromptSpec:
        return PromptSpec(
            system_prompt="paper",
            user_prompt=json.dumps({"blueprint": blueprint, "repair_errors": repair_errors or []}),
            stage="paper_draft",
        )

    def verify_paper(self, paper_json: dict[str, Any], difficulty_mode: str) -> VerificationReport:
        self.verify_calls += 1
        scope = paper_json.get("chinese_question", {}).get("scope_notes", "")
        ok = scope != "BAD_MATH"
        return VerificationReport(
            passed=ok,
            checks=[
                VerificationCheck(
                    check_id="math_01",
                    category="math",
                    passed=ok,
                    message="All arithmetic assertions passed." if ok else "Math sum mismatch in Table 1.",
                )
            ],
            errors=[] if ok else ["Math sum mismatch in Table 1."],
        )

    def build_answer_key_prompt(
        self, paper_json: dict[str, Any], blueprint: dict[str, Any], difficulty_mode: str
    ) -> PromptSpec:
        return PromptSpec(system_prompt="answer_key", user_prompt="build key", stage="answer_key")

    def build_grading_prompt(
        self,
        paper_json: dict[str, Any],
        answer_key_json: dict[str, Any],
        question_key: str,
        essay_text: str,
        difficulty_mode: str,
    ) -> PromptSpec:
        return PromptSpec(system_prompt="grader", user_prompt=essay_text, stage="grader")

    def compute_deterministic_essay_metrics(self, question_key: str, essay_text: str) -> dict[str, Any]:
        words = len(essay_text.split()) if question_key == "en" else len(essay_text.replace(" ", ""))
        return {"word_count": words, "paragraph_count": max(1, len([p for p in essay_text.splitlines() if p.strip()]))}

    def render_pdf_html(self, *args: Any, **kwargs: Any) -> str:
        return "<html><body>PDF</body></html>"


class _ScriptedPipelineProvider(BaseLLMProvider):
    """Returns scripted payloads per stage, optionally failing verification N times first."""

    def __init__(self, fail_verify_times: int = 0) -> None:
        self.fail_verify_times = fail_verify_times
        self.paper_draft_calls = 0
        self.seen_repair_prompts: list[str] = []

    async def complete(self, request: LLMRequest) -> LLMResponse:
        if request.stage == "blueprint":
            cn_topic = request.context.get("cn_topic", {})
            en_topic = request.context.get("en_topic", {})
            payload: Any = {
                "cn_title": cn_topic.get("title_zh", "中文題目"),
                "en_title": en_topic.get("title_en", "English Case"),
                "cn_tension": cn_topic.get("tension_archetype", "tech_new_economy"),
                "en_tension": en_topic.get("tension_archetype", "welfare_distribution"),
            }
        elif request.stage == "paper_draft":
            self.paper_draft_calls += 1
            if self.paper_draft_calls > 1:
                self.seen_repair_prompts.append(request.user_prompt)
            bp = request.context.get("blueprint", {})
            valid = self.paper_draft_calls > self.fail_verify_times
            payload = _make_sample_paper_payload(
                mode=request.context.get("difficulty_mode", "realistic"),
                cn_title=bp.get("cn_title", "中文題目"),
                en_title=bp.get("en_title", "English Case"),
                cn_tension=bp.get("cn_tension", "tech_new_economy"),
                en_tension=bp.get("en_tension", "welfare_distribution"),
                valid_flag=valid,
            )
        elif request.stage == "answer_key":
            payload = _make_sample_answer_key()
        elif request.stage == "grader":
            payload = _make_sample_grading_report(request.context.get("question_key", "cn"))
        else:
            payload = {"clusters": []}

        return LLMResponse(
            content=json.dumps(payload, ensure_ascii=False),
            prompt_tokens=150,
            completion_tokens=120,
            latency_ms=10,
            model=request.model,
            provider_name="scripted",
        )


async def _seed_routing(db: AsyncSession) -> None:
    provider = LLMProviderConfig(
        name="Mock Local",
        provider_type="mock",
        models_json=["mock-jre-v1"],
        is_enabled=True,
    )
    db.add(provider)
    await db.flush()
    for stage in ("fast_screen", "blueprint", "paper_draft", "answer_key", "grader"):
        db.add(
            LLMRoutingConfig(
                stage=stage,
                provider_id=provider.id,
                model_name="mock-jre-v1",
                temperature=0.3,
                max_tokens=4096,
            )
        )
    await db.commit()


@pytest.mark.asyncio
async def test_generate_single_paper_with_verification_repair_loop(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    await _seed_routing(db_session)
    pack = _FakePack()
    provider = _ScriptedPipelineProvider(fail_verify_times=1)
    router = LLMRouter(db_session, settings=test_settings, provider_override=provider)

    paper = await generate_single_paper(
        db=db_session,
        pack=pack,
        llm_router=router,
        difficulty_mode="realistic",
        custom_topic="香港網約車規管",
        as_of_date=date(2026, 12, 6),
    )
    assert paper.paper_code == "2026-JRE-20261206-01"
    assert paper.is_published is True
    assert paper.verification_report_json["passed"] is True
    assert provider.paper_draft_calls == 2  # 1 failed + 1 automatic repair succeeded
    assert len(provider.seen_repair_prompts) == 1
    assert "Math sum mismatch" in provider.seen_repair_prompts[0]

    # Next paper on same date gets incremented code
    code2 = await generate_paper_code(db_session, "hk-jre", date(2026, 12, 6))
    assert code2 == "2026-JRE-20261206-02"


@pytest.mark.asyncio
async def test_generate_single_paper_refuses_publish_after_repair_exhausted(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    await _seed_routing(db_session)
    pack = _FakePack()
    provider = _ScriptedPipelineProvider(fail_verify_times=5)
    router = LLMRouter(db_session, settings=test_settings, provider_override=provider)

    with pytest.raises(PaperVerificationError):
        await generate_single_paper(
            db=db_session,
            pack=pack,
            llm_router=router,
            difficulty_mode="realistic",
            as_of_date=date(2026, 12, 6),
        )
    # 1 initial + 2 automatic repair loops = 3 total attempts
    assert provider.paper_draft_calls == 3
    papers = (await db_session.execute(select(ExamPaper))).scalars().all()
    assert len(papers) == 0


@pytest.mark.asyncio
async def test_run_daily_batch_generates_multiple_diverse_papers(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    await _seed_routing(db_session)
    db_session.add(
        SchedulerSettings(
            pack_id="hk-jre",
            enabled=True,
            cron_expr="0 7 * * *",
            timezone="Asia/Hong_Kong",
            daily_paper_count=2,
            default_mode="realistic",
        )
    )
    db_session.add_all(
        [
            PolicyCluster(
                pack_id="hk-jre",
                cluster_date=date(2026, 12, 6),
                title_zh="網約車規管",
                title_en="Ride-Hailing Regulation",
                tension_archetype="tech_new_economy",
                policy_summary="Summary 1",
                stakeholders_json=["市民", "的士業"],
                source_article_ids_json=[],
                score=95,
                status="ready",
            ),
            PolicyCluster(
                pack_id="hk-jre",
                cluster_date=date(2026, 12, 6),
                title_zh="公營醫療收費檢討",
                title_en="Public Healthcare Fee Review",
                tension_archetype="welfare_distribution",
                policy_summary="Summary 2",
                stakeholders_json=["病人", "醫管局"],
                source_article_ids_json=[],
                score=90,
                status="ready",
            ),
            PolicyCluster(
                pack_id="hk-jre",
                cluster_date=date(2026, 12, 6),
                title_zh="都市固體廢物收費",
                title_en="Municipal Solid Waste Charging",
                tension_archetype="resources_environment",
                policy_summary="Summary 3",
                stakeholders_json=["住戶", "物管"],
                source_article_ids_json=[],
                score=88,
                status="ready",
            ),
        ]
    )
    await db_session.commit()

    pack = _FakePack()
    router = LLMRouter(
        db_session, settings=test_settings, provider_override=_ScriptedPipelineProvider()
    )
    job, papers = await run_daily_batch(
        db=db_session,
        pack=pack,
        llm_router=router,
        paper_count=2,
        difficulty_mode="realistic",
        run_crawl=False,
        as_of_date=date(2026, 12, 6),
    )
    assert job.status == "succeeded"
    assert len(papers) == 2
    assert len(job.result_paper_ids_json) == 2
    assert papers[0].paper_code != papers[1].paper_code


@pytest.mark.asyncio
async def test_grading_service_persists_for_user_and_ephemeral_for_byok_guest(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    await _seed_routing(db_session)
    user = User(
        email="grader@openexam.test",
        password_hash=hash_password("Pass1234!"),
        display_name="Candidate",
        role="user",
    )
    db_session.add(user)
    pack = _FakePack()
    router = LLMRouter(
        db_session, settings=test_settings, provider_override=_ScriptedPipelineProvider()
    )
    paper = await generate_single_paper(
        db=db_session,
        pack=pack,
        llm_router=router,
        as_of_date=date(2026, 12, 6),
    )

    # 1. Authenticated user -> persisted
    attempt, report, persisted = await grade_essay(
        db=db_session,
        pack=pack,
        llm_router=router,
        paper=paper,
        question_key="cn",
        essay_text="本人有條件支持分階段規管網約車平台。\n第二段回應最強反方意見。",
        elapsed_seconds=1800,
        user=user,
    )
    assert persisted is True
    assert attempt is not None
    assert attempt.status == "graded"
    assert attempt.overall_score == 78.5
    assert report.deterministic_metrics["paragraph_count"] == 2

    # 2. Guest with BYOK -> not persisted
    guest_attempt, guest_report, guest_persisted = await grade_essay(
        db=db_session,
        pack=pack,
        llm_router=router,
        paper=paper,
        question_key="en",
        essay_text="This paper evaluates the proposed healthcare fee adjustment across three dimensions.",
        elapsed_seconds=900,
        user=None,
        byok=BYOKConfig(provider="mock", model="mock-jre-v1", api_key=""),
    )
    assert guest_persisted is False
    assert guest_attempt is None
    assert guest_report.question_key == "en"
    assert guest_report.deterministic_metrics["word_count"] == 11

    saved_attempts = (await db_session.execute(select(ExamAttempt))).scalars().all()
    assert len(saved_attempts) == 1


@pytest.mark.asyncio
async def test_scheduler_cron_validation_and_live_reschedule() -> None:
    trigger = validate_cron_expr("0 7 * * *", "Asia/Hong_Kong")
    assert trigger is not None

    with pytest.raises(ValueError):
        validate_cron_expr("invalid cron", "Asia/Hong_Kong")

    sched = OpenExamScheduler()
    sched.start()
    try:
        assert sched.is_running is True
        row = SchedulerSettings(
            pack_id="hk-jre",
            enabled=True,
            cron_expr="30 6 * * *",
            timezone="Asia/Hong_Kong",
            daily_paper_count=2,
            default_mode="realistic",
        )
        sched.reschedule_pack(row)
        assert sched.get_job("hk-jre") is not None

        row.enabled = False
        sched.reschedule_pack(row)
        assert sched.get_job("hk-jre") is None
    finally:
        sched.shutdown()
        assert sched.is_running is False


@pytest.mark.asyncio
async def test_api_e2e_guest_user_byok_and_admin_flows(
    api_client, monkeypatch: pytest.MonkeyPatch
) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(
        "app.security_net._resolve_host_ips",
        lambda host, port: [ipaddress.ip_address("93.184.216.34")],
    )
    # 1. Health & Packs
    health = await api_client.get("/api/v1/health")
    assert health.status_code == 200
    h_data = health.json()
    assert h_data["status"] == "ok"
    assert "hk-jre" in h_data["active_packs"]
    assert h_data["scheduler_running"] is False

    packs = await api_client.get("/api/v1/packs")
    assert packs.status_code == 200
    pack_list = packs.json()
    assert len(pack_list) >= 1
    assert pack_list[0]["pack_id"] == "hk-jre"
    assert len(pack_list[0]["taxonomy"]) == 6

    # 2. Bootstrap showcase clusters & verified paper immediately available to guests
    clusters = await api_client.get("/api/v1/radar/clusters?pack_id=hk-jre")
    assert clusters.status_code == 200
    c_data = clusters.json()
    assert c_data["total"] >= 1
    assert len(c_data["available_dates"]) >= 1

    papers = await api_client.get("/api/v1/papers?pack_id=hk-jre")
    assert papers.status_code == 200
    p_list = papers.json()
    assert p_list["total"] >= 1
    showcase_id = p_list["items"][0]["id"]
    assert p_list["items"][0]["verification_passed"] is True
    assert p_list["items"][0]["verification_checks_count"] > 0

    detail = await api_client.get(f"/api/v1/papers/{showcase_id}")
    assert detail.status_code == 200
    d_data = detail.json()
    assert "chinese_question" in d_data["paper_json"]
    assert "english_question" in d_data["paper_json"]
    assert "chinese_key" in d_data["answer_key_json"]

    # PDF export route (verified end-to-end when Chromium is present)
    from app.services.pdf_exporter import find_chromium_binary

    if find_chromium_binary():
        pdf_resp = await api_client.get(f"/api/v1/papers/{showcase_id}/pdf?include_answers=false")
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"].startswith("application/pdf")
        assert pdf_resp.content.startswith(b"%PDF-")

    # 3. Guest auth/me & RBAC guards
    me_guest = await api_client.get("/api/v1/auth/me")
    assert me_guest.status_code == 200
    assert me_guest.json() == {"authenticated": False, "user": None, "quota": None}
    assert (await api_client.get("/api/v1/admin/sources")).status_code == 401

    # Guest without BYOK cannot grade or generate
    no_byok_grade = await api_client.post(
        "/api/v1/attempts/grade",
        json={"paper_id": showcase_id, "question_key": "cn", "essay_text": "測試內容", "elapsed_seconds": 60},
    )
    assert no_byok_grade.status_code == 401

    # Guest WITH BYOK can grade ephemerally (persisted=False) & generate paper
    byok_headers = {"X-OpenExam-BYOK-Provider": "mock", "X-OpenExam-BYOK-Model": "mock-jre-v1"}
    byok_grade = await api_client.post(
        "/api/v1/attempts/grade",
        headers=byok_headers,
        json={
            "paper_id": showcase_id,
            "question_key": "cn",
            "essay_text": "本人建議先針對甲級寫字樓分階段推展，並釐清第610章法定責任主體與非數據中心分母口徑。",
            "elapsed_seconds": 300,
        },
    )
    assert byok_grade.status_code == 200
    bg = byok_grade.json()
    assert bg["persisted"] is False
    assert bg["attempt"] is None
    assert 0 <= bg["grading"]["overall_score"] <= 100

    byok_gen = await api_client.post(
        "/api/v1/papers/generate",
        headers=byok_headers,
        json={"pack_id": "hk-jre", "difficulty_mode": "foundation", "custom_topic": "長者居家照護電子券"},
    )
    assert byok_gen.status_code == 201
    assert byok_gen.json()["paper"]["difficulty_mode"] == "foundation"
    assert byok_gen.json()["paper"]["verification_passed"] is True

    # 4. Register regular user, save draft, grade, check dashboard stats, verify 403 on admin
    reg = await api_client.post(
        "/api/v1/auth/register",
        json={"email": "candidate@openexam.test", "password": "StrongPass123!", "display_name": "Candidate A"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]

    me_user = await api_client.get("/api/v1/auth/me")
    assert me_user.status_code == 200
    assert me_user.json()["authenticated"] is True
    assert me_user.json()["user"]["role"] == "user"

    # Regular user blocked from admin console (403)
    assert (await api_client.get("/api/v1/admin/sources")).status_code == 403

    draft_resp = await api_client.post(
        "/api/v1/attempts/draft",
        json={"paper_id": showcase_id, "question_key": "en", "draft_text": "Initial draft paragraph.", "elapsed_seconds": 120},
    )
    assert draft_resp.status_code == 200
    draft_id = draft_resp.json()["id"]

    grade_resp = await api_client.post(
        "/api/v1/attempts/grade",
        json={
            "paper_id": showcase_id,
            "question_key": "en",
            "essay_text": "This assessment highlights the Year-1 cash-flow shortfall and non-representative sample bias.",
            "elapsed_seconds": 900,
            "attempt_id": draft_id,
        },
    )
    assert grade_resp.status_code == 200
    assert grade_resp.json()["persisted"] is True
    assert grade_resp.json()["attempt"]["id"] == draft_id

    attempts_list = await api_client.get(f"/api/v1/attempts?paper_id={showcase_id}")
    assert attempts_list.status_code == 200
    assert len(attempts_list.json()["items"]) == 1

    stats = await api_client.get("/api/v1/dashboard/stats")
    assert stats.status_code == 200
    st = stats.json()
    assert st["total_attempts"] == 1
    assert st["graded_attempts"] == 1
    assert st["quota"]["grade_used"] == 1

    # Logout & login as bootstrap admin
    assert (await api_client.post("/api/v1/auth/logout")).status_code == 200
    assert (await api_client.get("/api/v1/auth/me")).json()["authenticated"] is False

    admin_login = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@openexam.test", "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    assert admin_login.json()["user"]["role"] == "admin"

    # 5. Admin Console: Sources CRUD
    src_list = await api_client.get("/api/v1/admin/sources?pack_id=hk-jre")
    assert src_list.status_code == 200
    assert len(src_list.json()["items"]) >= 1

    src_create = await api_client.post(
        "/api/v1/admin/sources",
        json={
            "pack_id": "hk-jre",
            "name": "Custom Policy RSS",
            "url": "https://custom.policy.hk/feed.xml",
            "source_type": "rss",
            "language": "zh-HK",
            "category": "custom",
            "is_enabled": True,
        },
    )
    assert src_create.status_code == 201
    src_id = src_create.json()["id"]

    src_patch = await api_client.patch(
        f"/api/v1/admin/sources/{src_id}",
        json={"is_enabled": False, "name": "Custom Policy RSS (Paused)"},
    )
    assert src_patch.status_code == 200
    assert src_patch.json()["is_enabled"] is False
    assert (await api_client.delete(f"/api/v1/admin/sources/{src_id}")).status_code == 204

    # 6. Admin Console: Scheduler + Daily Batch Pipeline
    sched_get = await api_client.get("/api/v1/admin/scheduler?pack_id=hk-jre")
    assert sched_get.status_code == 200

    bad_cron = await api_client.put(
        "/api/v1/admin/scheduler",
        json={
            "pack_id": "hk-jre",
            "enabled": True,
            "cron_expr": "bad cron",
            "timezone": "Asia/Hong_Kong",
            "daily_paper_count": 2,
            "default_mode": "realistic",
        },
    )
    assert bad_cron.status_code == 422

    sched_put = await api_client.put(
        "/api/v1/admin/scheduler",
        json={
            "pack_id": "hk-jre",
            "enabled": True,
            "cron_expr": "30 6 * * *",
            "timezone": "Asia/Hong_Kong",
            "daily_paper_count": 2,
            "default_mode": "realistic",
        },
    )
    assert sched_put.status_code == 200
    assert sched_put.json()["cron_expr"] == "30 6 * * *"

    daily_run = await api_client.post(
        "/api/v1/admin/pipeline/run-daily",
        json={"pack_id": "hk-jre", "paper_count": 2, "difficulty_mode": "realistic", "run_crawl": False},
    )
    assert daily_run.status_code == 200
    dr = daily_run.json()
    assert dr["job"]["status"] == "succeeded"
    assert len(dr["generated_papers"]) == 2

    jobs_resp = await api_client.get("/api/v1/admin/jobs?limit=10")
    assert jobs_resp.status_code == 200
    assert len(jobs_resp.json()["items"]) >= 1

    # 7. Admin Console: LLM Providers (masked secrets), Routing & Usage Ledger
    secret_val = "sk-admin-secret-provider-key-9876"
    prov_create = await api_client.post(
        "/api/v1/admin/llm/providers",
        json={
            "name": "OpenAI Prod",
            "provider_type": "openai",
            "base_url": "https://api.openai.com/v1",
            "api_key": secret_val,
            "models": ["gpt-4o", "gpt-4o-mini"],
            "is_enabled": True,
        },
    )
    assert prov_create.status_code == 201
    prov_body = prov_create.json()
    assert secret_val not in json.dumps(prov_body)
    assert prov_body["api_key_masked"] == "sk-...9876"
    assert prov_body["has_api_key"] is True

    prov_list = await api_client.get("/api/v1/admin/llm/providers")
    assert prov_list.status_code == 200
    assert secret_val not in prov_list.text
    mock_prov = next(p for p in prov_list.json()["items"] if p["provider_type"] == "mock")

    test_conn = await api_client.post(
        f"/api/v1/admin/llm/providers/{mock_prov['id']}/test",
        json={"model_name": "mock-jre-v1"},
    )
    assert test_conn.status_code == 200
    assert test_conn.json()["ok"] is True

    routing = await api_client.get("/api/v1/admin/llm/routing")
    assert routing.status_code == 200
    assert len(routing.json()["items"]) == 5

    routing_put = await api_client.put(
        "/api/v1/admin/llm/routing",
        json={
            "routes": [
                {
                    "stage": "grader",
                    "provider_id": mock_prov["id"],
                    "model_name": "mock-jre-v1",
                    "temperature": 0.15,
                    "max_tokens": 4096,
                }
            ]
        },
    )
    assert routing_put.status_code == 200

    usage = await api_client.get("/api/v1/admin/llm/usage?days=30")
    assert usage.status_code == 200
    assert usage.json()["total_calls"] > 0

    # 8. Admin Console: Users & Quotas
    users_resp = await api_client.get("/api/v1/admin/users")
    assert users_resp.status_code == 200
    assert len(users_resp.json()["items"]) >= 2

    user_patch = await api_client.patch(
        f"/api/v1/admin/users/{user_id}",
        json={"daily_grade_quota": 20, "daily_gen_quota": 5},
    )
    assert user_patch.status_code == 200
    assert user_patch.json()["daily_grade_quota"] == 20


def test_cli_argument_parser() -> None:
    from app.cli import build_parser

    parser = build_parser()
    crawl_args = parser.parse_args(["crawl", "--pack", "hk-jre"])
    assert crawl_args.command == "crawl"
    assert crawl_args.pack == "hk-jre"
    assert crawl_args.no_cluster is False

    daily_args = parser.parse_args(["generate-daily", "--pack", "hk-jre", "--count", "2"])
    assert daily_args.command == "generate-daily"
    assert daily_args.count == 2

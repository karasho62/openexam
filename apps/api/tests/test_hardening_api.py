"""Focused hardening & spec-alignment tests: production guard, bootstrap routing, auth refresh,
quota race prevention, attempt history, unpublished paper isolation, admin guards, C6/C8, Stage-3 repair."""

from __future__ import annotations

import asyncio
import copy
import ipaddress
import json
from datetime import date
from pathlib import Path

import httpx
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.quota import count_daily_usage, release_quota_slot, reserve_quota_slot
from app.auth.security import ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME, hash_password
from app.bootstrap import bootstrap_application
from app.config import Settings, get_settings
from app.db.models import (
    ExamAttempt,
    ExamPaper,
    LLMProviderConfig,
    LLMRoutingConfig,
    PipelineJob,
    PolicyCluster,
    SchedulerSettings,
    User,
)
from app.llm.providers import BaseLLMProvider
from app.llm.router import LLMRouter
from app.llm.types import LLMRequest, LLMResponse
from app.packs import register_builtin_packs, registry
from app.packs.hk_jre.mock_fixtures import get_mock_answer_key, get_mock_blueprint, get_mock_paper
from app.pipeline.orchestrator import PaperVerificationError, generate_single_paper
from app.services.grading_service import grade_essay


class TestProductionSecurityAndBootstrap:
    def test_validate_production_security_rejects_weak_defaults_and_wildcard_cors(self) -> None:
        # Wildcard CORS rejected even in development when allow_credentials=True
        dev_wildcard = Settings(environment="development", cors_origins="*")
        with pytest.raises(RuntimeError, match="CORS|Wildcard|\\*"):
            dev_wildcard.validate_production_security()

        # Production rejects default secret, default admin password, empty encryption_key, insecure cookie
        bad_prod = Settings(
            environment="production",
            secret_key="dev-insecure-change-me-in-production-openexam-secret-key",
            admin_password="ChangeMe123!",
            encryption_key="",
            cookie_secure=False,
            cors_origins="https://openexam.example.com",
        )
        with pytest.raises(RuntimeError) as exc:
            bad_prod.validate_production_security()
        msg = str(exc.value).lower()
        assert "secret_key" in msg
        assert "admin_password" in msg
        assert "encryption_key" in msg
        assert "cookie_secure" in msg

        # Invalid Fernet key also rejected
        bad_fernet = Settings(
            environment="production",
            secret_key="a" * 48,
            admin_password="VeryStrongAdminPassword!99",
            encryption_key="not-a-valid-fernet-key",
            cookie_secure=True,
            cors_origins="https://openexam.example.com",
        )
        with pytest.raises(RuntimeError, match="encryption_key|Fernet"):
            bad_fernet.validate_production_security()

        # Valid production settings pass cleanly
        good_prod = Settings(
            environment="production",
            secret_key="a" * 48,
            admin_password="VeryStrongAdminPassword!99",
            encryption_key=Fernet.generate_key().decode("utf-8"),
            cookie_secure=True,
            cors_origins="https://openexam.example.com",
        )
        good_prod.validate_production_security()

    @pytest.mark.asyncio
    async def test_bootstrap_auto_routes_to_real_env_llm_key_and_skips_showcase_by_default(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from app.db.base import create_all_tables, get_engine, get_session_factory, init_engine

        db_file = tmp_path / "env_autoroute.db"
        monkeypatch.setenv("TESTING", "1")
        monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file}")
        monkeypatch.setenv("OPENAI_API_KEY", "sk-real-env-key-1234567890")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "")
        monkeypatch.setenv("GEMINI_API_KEY", "")
        monkeypatch.delenv("SEED_INITIAL_SHOWCASE", raising=False)
        get_settings.cache_clear()
        cfg = get_settings()
        assert cfg.should_seed_initial_showcase is False

        init_engine(cfg)
        await create_all_tables()
        try:
            await bootstrap_application(settings=cfg)
            factory = get_session_factory()
            async with factory() as db:
                routes = list((await db.execute(select(LLMRoutingConfig))).scalars().all())
                assert len(routes) == 5
                by_stage = {r.stage: r for r in routes}
                openai_prov = (
                    await db.execute(
                        select(LLMProviderConfig).where(LLMProviderConfig.provider_type == "openai")
                    )
                ).scalar_one()
                assert by_stage["fast_screen"].provider_id == openai_prov.id
                assert by_stage["fast_screen"].model_name == "gpt-4o-mini"
                for stage in ("blueprint", "paper_draft", "answer_key", "grader"):
                    assert by_stage[stage].provider_id == openai_prov.id
                    assert by_stage[stage].model_name == "gpt-4o"

                # Showcase paper should NOT be seeded automatically when real key is configured
                papers = (await db.execute(select(ExamPaper))).scalars().all()
                assert len(papers) == 0
        finally:
            await get_engine().dispose()
            get_settings.cache_clear()


class _AnswerKeyRepairProvider(BaseLLMProvider):
    """Emits valid paper, then an answer key missing a trap on attempt 1 and complete on attempt 2."""

    def __init__(self, fail_ak_times: int = 1) -> None:
        self.fail_ak_times = fail_ak_times
        self.ak_calls = 0

    async def complete(self, request: LLMRequest) -> LLMResponse:
        if request.stage == "blueprint":
            payload = get_mock_blueprint({}, {}, "realistic", "2026-12-06", variant=0)
        elif request.stage == "paper_draft":
            payload = get_mock_paper("realistic", "2026-12-06", variant=0)
        elif request.stage == "answer_key":
            self.ak_calls += 1
            payload = copy.deepcopy(
                get_mock_answer_key(
                    "realistic", paper_json=request.context.get("paper_json")
                )
            )
            if self.ak_calls <= self.fail_ak_times:
                # Drop a planted trap resolution so pack.verify_answer_key fails
                payload["chinese_key"]["trap_resolutions"] = payload["chinese_key"][
                    "trap_resolutions"
                ][1:]
        else:
            payload = {"status": "ok"}

        return LLMResponse(
            content=json.dumps(payload, ensure_ascii=False),
            prompt_tokens=100,
            completion_tokens=100,
            latency_ms=5,
            model=request.model,
            provider_name="ak-repair-test",
        )


@pytest.mark.asyncio
async def test_orchestrator_repairs_missing_answer_key_trap_resolutions(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    register_builtin_packs()
    pack = registry.get("hk-jre")
    provider_row = LLMProviderConfig(
        name="Mock Local AK",
        provider_type="mock",
        models_json=["mock-jre-v1"],
        is_enabled=True,
    )
    db_session.add(provider_row)
    await db_session.flush()
    for stage in ("fast_screen", "blueprint", "paper_draft", "answer_key", "grader"):
        db_session.add(
            LLMRoutingConfig(
                stage=stage, provider_id=provider_row.id, model_name="mock-jre-v1"
            )
        )
    await db_session.commit()

    # 1. Fails once, repairs cleanly on retry, and merges ak checks into verification_report_json
    scripted = _AnswerKeyRepairProvider(fail_ak_times=1)
    router = LLMRouter(db_session, settings=test_settings, provider_override=scripted)
    paper = await generate_single_paper(
        db=db_session,
        pack=pack,
        llm_router=router,
        difficulty_mode="realistic",
        as_of_date=date(2026, 12, 6),
    )
    assert scripted.ak_calls == 2
    check_ids = [c["check_id"] for c in paper.verification_report_json["checks"]]
    assert "ak.cn.trap_resolutions" in check_ids
    assert "ak.en.trap_resolutions" in check_ids

    # 2. Fails persistently -> raises PaperVerificationError
    always_bad = _AnswerKeyRepairProvider(fail_ak_times=5)
    router2 = LLMRouter(db_session, settings=test_settings, provider_override=always_bad)
    with pytest.raises(PaperVerificationError, match="answer key"):
        await generate_single_paper(
            db=db_session,
            pack=pack,
            llm_router=router2,
            difficulty_mode="realistic",
            as_of_date=date(2026, 12, 6),
        )
    assert always_bad.ak_calls == 2


@pytest.mark.asyncio
async def test_quota_atomic_reservation_prevents_concurrent_overshoot(
    db_session: AsyncSession,
) -> None:
    user = User(
        email="race@openexam.test",
        password_hash=hash_password("StrongPass123!"),
        display_name="Race User",
        role="user",
        daily_grade_quota=1,
        daily_gen_quota=1,
    )
    db_session.add(user)
    await db_session.commit()

    slot1 = await reserve_quota_slot(db_session, user=user, byok=None, action="grade")
    assert slot1 is not None
    assert slot1.status == "pending"
    assert await count_daily_usage(db_session, user.id, "grade") == 1

    # Second concurrent request while slot1 is pending MUST get 429
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        await reserve_quota_slot(db_session, user=user, byok=None, action="grade")
    assert exc.value.status_code == 429

    # Releasing slot frees quota when no ok log was recorded
    await release_quota_slot(db_session, slot1)
    assert await count_daily_usage(db_session, user.id, "grade") == 0


@pytest.mark.asyncio
async def test_grading_validates_attempt_ownership_before_llm_and_preserves_graded_history(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    await bootstrap_application(db=db_session, settings=test_settings)
    pack = registry.get("hk-jre")
    paper = (await db_session.execute(select(ExamPaper).limit(1))).scalar_one()

    u1 = User(email="u1@openexam.test", password_hash=hash_password("Pass1234!"), display_name="U1", role="user")
    u2 = User(email="u2@openexam.test", password_hash=hash_password("Pass1234!"), display_name="U2", role="user")
    db_session.add_all([u1, u2])
    await db_session.commit()

    llm_calls = 0

    class _CountingMock(BaseLLMProvider):
        async def complete(self, request: LLMRequest) -> LLMResponse:
            nonlocal llm_calls
            llm_calls += 1
            payload = pack.mock_stage_response(request.stage, request.context)
            return LLMResponse(
                content=json.dumps(payload, ensure_ascii=False),
                prompt_tokens=10,
                completion_tokens=10,
                latency_ms=1,
                model="mock-jre-v1",
                provider_name="counting",
            )

    router = LLMRouter(db_session, settings=test_settings, provider_override=_CountingMock())

    # First grade creates graded attempt #1
    att1, _, _ = await grade_essay(
        db=db_session,
        pack=pack,
        llm_router=router,
        paper=paper,
        question_key="cn",
        essay_text="第一次作答內容，分析商廈空調規管口徑與第610章法定權限。",
        user=u1,
    )
    assert att1 is not None
    assert llm_calls == 1

    # Passing another user's attempt_id must fail with 404 BEFORE invoking LLM!
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        await grade_essay(
            db=db_session,
            pack=pack,
            llm_router=router,
            paper=paper,
            question_key="cn",
            essay_text="Unauthorized hijack",
            user=u2,
            attempt_id=att1.id,
        )
    assert exc.value.status_code == 404
    assert llm_calls == 1  # LLM was NOT called!

    # Re-grading with an already-graded attempt_id MUST preserve att1 and create a new ExamAttempt row
    att2, _, _ = await grade_essay(
        db=db_session,
        pack=pack,
        llm_router=router,
        paper=paper,
        question_key="cn",
        essay_text="第二次修訂作答內容，補充綠色租約及資助配套。",
        user=u1,
        attempt_id=att1.id,
    )
    assert att2 is not None
    assert att2.id != att1.id
    all_u1_attempts = (
        await db_session.execute(select(ExamAttempt).where(ExamAttempt.user_id == u1.id))
    ).scalars().all()
    assert len(all_u1_attempts) == 2


@pytest.mark.asyncio
async def test_api_auth_refresh_duplicate_register_guest_byok_isolation_and_admin_guards(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.security_net._resolve_host_ips",
        lambda host, port: [ipaddress.ip_address("93.184.216.34")],
    )

    # 1. Guest BYOK paper generation: saves is_published=False, does NOT consume PolicyCluster,
    #    and auto-selects highest-scoring ready cluster when cluster_id & custom_topic omitted (C6)
    clusters_before = (await db_session.execute(select(PolicyCluster))).scalars().all()
    ready_before = [c for c in clusters_before if c.status == "ready"]
    assert len(ready_before) >= 1
    top_ready = sorted(
        ready_before,
        key=lambda c: (-c.score, -c.cluster_date.toordinal(), -c.id),
    )[0]

    byok_headers = {"X-OpenExam-BYOK-Provider": "mock", "X-OpenExam-BYOK-Model": "mock-jre-v1"}
    guest_gen = await api_client.post(
        "/api/v1/papers/generate",
        headers=byok_headers,
        json={"pack_id": "hk-jre", "difficulty_mode": "realistic"},
    )
    assert guest_gen.status_code == 201
    guest_paper = guest_gen.json()["paper"]
    guest_paper_id = guest_paper["id"]
    assert guest_paper["is_published"] is False
    assert guest_paper["source_cluster_id"] == top_ready.id

    # Verify PolicyCluster status stayed "ready"
    await db_session.refresh(top_ready)
    assert top_ready.status == "ready"

    # Verify PipelineJob standardized job_type="generate_paper" and status="succeeded" (C8)
    job_row = (
        await db_session.execute(
            select(PipelineJob).where(PipelineJob.id == guest_gen.json()["job_id"])
        )
    ).scalar_one()
    assert job_row.job_type == "generate_paper"
    assert job_row.status == "succeeded"

    # Unpublished paper MUST be hidden from guests on GET /papers/{id}, /pdf, and /attempts/grade
    assert (await api_client.get(f"/api/v1/papers/{guest_paper_id}")).status_code == 404
    assert (await api_client.get(f"/api/v1/papers/{guest_paper_id}/pdf")).status_code == 404
    assert (
        await api_client.post(
            "/api/v1/attempts/grade",
            headers=byok_headers,
            json={
                "paper_id": guest_paper_id,
                "question_key": "cn",
                "essay_text": "test",
                "elapsed_seconds": 10,
            },
        )
    ).status_code == 404

    # 2. Register user, verify refresh cookie path=/api/v1/auth, test POST /auth/refresh, test duplicate 409
    reg_resp = await api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "refresh-user@openexam.test",
            "password": "StrongPassword123!",
            "display_name": "Refresh Tester",
        },
    )
    assert reg_resp.status_code == 201
    set_cookie_headers = reg_resp.headers.get_list("set-cookie")
    refresh_cookie_hdr = next(h for h in set_cookie_headers if REFRESH_COOKIE_NAME in h)
    assert "path=/api/v1/auth" in refresh_cookie_hdr.lower()

    # Duplicate register -> 409 (and test concurrent race too)
    dup_resp = await api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "refresh-user@openexam.test",
            "password": "StrongPassword123!",
            "display_name": "Refresh Tester Dup",
        },
    )
    assert dup_resp.status_code == 409

    # Regular user still cannot access someone else's unpublished paper (draft/detail/grade)
    assert (await api_client.get(f"/api/v1/papers/{guest_paper_id}")).status_code == 404
    assert (
        await api_client.post(
            "/api/v1/attempts/draft",
            json={
                "paper_id": guest_paper_id,
                "question_key": "cn",
                "draft_text": "hijack",
                "elapsed_seconds": 5,
            },
        )
    ).status_code == 404

    # Test POST /api/v1/auth/refresh rotates cookies and returns user
    refresh_token_val = api_client.cookies.get(REFRESH_COOKIE_NAME)
    assert refresh_token_val
    api_client.cookies.delete(ACCESS_COOKIE_NAME)
    api_client.cookies.set(REFRESH_COOKIE_NAME, refresh_token_val)
    ref_resp = await api_client.post("/api/v1/auth/refresh")
    assert ref_resp.status_code == 200
    assert ref_resp.json()["user"]["email"] == "refresh-user@openexam.test"
    assert ACCESS_COOKIE_NAME in ref_resp.cookies

    # Refresh with access token instead of refresh token -> 401
    api_client.cookies.set(REFRESH_COOKIE_NAME, ref_resp.cookies.get(ACCESS_COOKIE_NAME) or "")
    bad_ref = await api_client.post("/api/v1/auth/refresh")
    assert bad_ref.status_code == 401

    # Missing-user login returns 401 cleanly
    bad_login = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@openexam.test", "password": "SomePassword123!"},
    )
    assert bad_login.status_code == 401

    # 3. Admin login + admin protections
    await api_client.post("/api/v1/auth/logout")
    admin_login = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@openexam.test", "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    admin_id = admin_login.json()["user"]["id"]

    # Admin CAN inspect unpublished guest paper
    assert (await api_client.get(f"/api/v1/papers/{guest_paper_id}")).status_code == 200

    # Admin cannot self-demote or self-deactivate (or demote last active admin)
    self_demote = await api_client.patch(
        f"/api/v1/admin/users/{admin_id}",
        json={"role": "user"},
    )
    assert self_demote.status_code == 400
    self_deact = await api_client.patch(
        f"/api/v1/admin/users/{admin_id}",
        json={"is_active": False},
    )
    assert self_deact.status_code == 400

    # Admin POST/PATCH /admin/sources rejects SSRF URLs
    bad_src = await api_client.post(
        "/api/v1/admin/sources",
        json={
            "pack_id": "hk-jre",
            "name": "Metadata Evil",
            "url": "http://169.254.169.254/latest/meta-data/",
            "source_type": "rss",
            "language": "en",
            "category": "custom",
            "is_enabled": True,
        },
    )
    assert bad_src.status_code == 400

    # GET /admin/scheduler validates unknown pack_id (404) and is strictly read-only
    assert (await api_client.get("/api/v1/admin/scheduler?pack_id=nonexistent-pack")).status_code == 404
    sched_rows_before = len((await db_session.execute(select(SchedulerSettings))).scalars().all())
    assert (await api_client.get("/api/v1/admin/scheduler?pack_id=hk-jre")).status_code == 200
    sched_rows_after = len((await db_session.execute(select(SchedulerSettings))).scalars().all())
    assert sched_rows_before == sched_rows_after

    # Corrupted encrypted key on LLM provider test returns clean 500 config error (no raw traceback)
    corrupt_prov = LLMProviderConfig(
        name="Bad Fernet Provider",
        provider_type="openai",
        base_url="https://api.openai.com/v1",
        api_key_encrypted="corrupt-ciphertext",
        models_json=["gpt-4o"],
        is_enabled=True,
    )
    db_session.add(corrupt_prov)
    await db_session.commit()
    await db_session.refresh(corrupt_prov)

    bad_test = await api_client.post(
        f"/api/v1/admin/llm/providers/{corrupt_prov.id}/test",
        json={"model_name": "gpt-4o"},
    )
    assert bad_test.status_code in (400, 500)
    assert "decrypt" in bad_test.json()["detail"].lower() or "encryption_key" in bad_test.json()["detail"].lower()


@pytest.mark.asyncio
async def test_concurrent_duplicate_register_returns_409(
    api_client: httpx.AsyncClient,
) -> None:
    payload = {
        "email": "concurrent-dup@openexam.test",
        "password": "StrongPassword123!",
        "display_name": "Race Candidate",
    }
    r1, r2 = await asyncio.gather(
        api_client.post("/api/v1/auth/register", json=payload),
        api_client.post("/api/v1/auth/register", json=payload),
    )
    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses == [201, 409]


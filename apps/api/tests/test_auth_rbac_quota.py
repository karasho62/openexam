"""Unit tests for Argon2id auth, JWT cookies, BYOK parsing, RBAC, and daily quotas."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import Depends, FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.byok import BYOKConfig, get_byok_config
from app.auth.dependencies import get_current_user, get_optional_user, require_admin
from app.auth.quota import check_llm_access_and_quota, get_user_quota_status
from app.auth.security import (
    ACCESS_COOKIE_NAME,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.config import Settings
from app.db.models import LLMUsageLog, User


def test_argon2id_password_hashing_and_verification() -> None:
    hashed = hash_password("StrongPass!2026")
    assert hashed != "StrongPass!2026"
    assert hashed.startswith("$argon2id$")
    assert verify_password(hashed, "StrongPass!2026") is True
    assert verify_password(hashed, "WrongPass!2026") is False
    assert verify_password("not-a-valid-hash", "StrongPass!2026") is False


def test_jwt_access_and_refresh_tokens(test_settings: Settings) -> None:
    access = create_access_token(user_id=42, role="admin", settings=test_settings)
    payload = decode_token(access, expected_type="access", settings=test_settings)
    assert payload is not None
    assert payload["sub"] == "42"
    assert payload["role"] == "admin"
    assert payload["type"] == "access"

    # Wrong expected type must be rejected
    assert decode_token(access, expected_type="refresh", settings=test_settings) is None

    refresh = create_refresh_token(user_id=42, role="admin", settings=test_settings)
    r_payload = decode_token(refresh, expected_type="refresh", settings=test_settings)
    assert r_payload is not None
    assert r_payload["sub"] == "42"

    # Tampered token must return None
    assert decode_token(access + "tampered", expected_type="access", settings=test_settings) is None


def test_byok_config_never_leaks_api_key_in_repr() -> None:
    secret = "sk-super-secret-plaintext-9999"
    cfg = BYOKConfig(provider="openai", model="gpt-4o", api_key=secret)
    assert secret not in repr(cfg)
    assert secret not in str(cfg)


@pytest.mark.asyncio
async def test_byok_header_parsing_and_validation() -> None:
    mini = FastAPI()

    @mini.get("/echo-byok")
    async def echo_byok(byok: BYOKConfig | None = Depends(get_byok_config)) -> dict:
        if byok is None:
            return {"present": False}
        return {
            "present": True,
            "provider": byok.provider,
            "model": byok.model,
            "base_url": byok.base_url,
            "has_key": bool(byok.api_key),
        }

    async with AsyncClient(transport=ASGITransport(app=mini), base_url="http://test") as client:
        # No headers -> None
        resp = await client.get("/echo-byok")
        assert resp.status_code == 200
        assert resp.json() == {"present": False}

        # Valid OpenAI BYOK headers
        resp = await client.get(
            "/echo-byok",
            headers={
                "X-OpenExam-BYOK-Provider": "openai",
                "X-OpenExam-BYOK-Model": "gpt-4o-mini",
                "X-OpenExam-BYOK-Key": "sk-user-byok-key-1234",
            },
        )
        assert resp.status_code == 200
        assert resp.json() == {
            "present": True,
            "provider": "openai",
            "model": "gpt-4o-mini",
            "base_url": None,
            "has_key": True,
        }

        # Missing API key for non-mock provider -> 400
        resp = await client.get(
            "/echo-byok",
            headers={
                "X-OpenExam-BYOK-Provider": "anthropic",
                "X-OpenExam-BYOK-Model": "claude-3-5-sonnet-latest",
            },
        )
        assert resp.status_code == 400

        # openai_compatible requires base URL -> 400
        resp = await client.get(
            "/echo-byok",
            headers={
                "X-OpenExam-BYOK-Provider": "openai_compatible",
                "X-OpenExam-BYOK-Model": "deepseek-chat",
                "X-OpenExam-BYOK-Key": "sk-123456",
            },
        )
        assert resp.status_code == 400

        # Mock BYOK allows omitted key
        resp = await client.get(
            "/echo-byok",
            headers={"X-OpenExam-BYOK-Provider": "mock"},
        )
        assert resp.status_code == 200
        assert resp.json()["provider"] == "mock"

        # Base URL forbidden for non-openai_compatible providers -> 400
        resp = await client.get(
            "/echo-byok",
            headers={
                "X-OpenExam-BYOK-Provider": "openai",
                "X-OpenExam-BYOK-Model": "gpt-4o",
                "X-OpenExam-BYOK-Key": "sk-123456",
                "X-OpenExam-BYOK-Base-URL": "https://evil.example.com/v1",
            },
        )
        assert resp.status_code == 400

        # SSRF private/HTTP base URL rejected for openai_compatible -> 400
        for bad_url in (
            "http://169.254.169.254/latest/meta-data",
            "https://127.0.0.1:8000/v1",
            "https://10.0.0.1/v1",
            "http://93.184.216.34/v1",
        ):
            resp = await client.get(
                "/echo-byok",
                headers={
                    "X-OpenExam-BYOK-Provider": "openai_compatible",
                    "X-OpenExam-BYOK-Model": "deepseek-chat",
                    "X-OpenExam-BYOK-Key": "sk-123456",
                    "X-OpenExam-BYOK-Base-URL": bad_url,
                },
            )
            assert resp.status_code == 400, f"Expected 400 for {bad_url}, got {resp.status_code}"

        # Malicious model path rejected -> 400
        resp = await client.get(
            "/echo-byok",
            headers={
                "X-OpenExam-BYOK-Provider": "gemini",
                "X-OpenExam-BYOK-Model": "../secret?x=1",
                "X-OpenExam-BYOK-Key": "AIza-123456",
            },
        )
        assert resp.status_code == 400


@pytest.mark.asyncio
async def test_byok_mock_blocked_for_guests_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.config import get_settings

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("TESTING", raising=False)
    get_settings.cache_clear()

    mini = FastAPI()

    @mini.get("/echo-byok")
    async def echo_byok(byok: BYOKConfig | None = Depends(get_byok_config)) -> dict:
        return {"provider": byok.provider if byok else None}

    try:
        async with AsyncClient(transport=ASGITransport(app=mini), base_url="http://test") as client:
            resp = await client.get(
                "/echo-byok",
                headers={"X-OpenExam-BYOK-Provider": "mock"},
            )
            assert resp.status_code in (400, 403)
    finally:
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_rbac_dependencies(db_session: AsyncSession, test_settings: Settings) -> None:
    regular = User(
        email="user@openexam.test",
        password_hash=hash_password("Pass1234!"),
        display_name="Regular User",
        role="user",
        is_active=True,
    )
    admin = User(
        email="boss@openexam.test",
        password_hash=hash_password("Pass1234!"),
        display_name="Boss Admin",
        role="admin",
        is_active=True,
    )
    inactive = User(
        email="inactive@openexam.test",
        password_hash=hash_password("Pass1234!"),
        display_name="Inactive User",
        role="user",
        is_active=False,
    )
    db_session.add_all([regular, admin, inactive])
    await db_session.commit()

    mini = FastAPI()

    @mini.get("/opt")
    async def opt_route(u: User | None = Depends(get_optional_user)) -> dict:
        return {"user": u.email if u else None}

    @mini.get("/me")
    async def me_route(u: User = Depends(get_current_user)) -> dict:
        return {"user": u.email}

    @mini.get("/admin")
    async def admin_route(u: User = Depends(require_admin)) -> dict:
        return {"admin": u.email}

    async with AsyncClient(transport=ASGITransport(app=mini), base_url="http://test") as client:
        # Guest
        assert (await client.get("/opt")).json() == {"user": None}
        assert (await client.get("/me")).status_code == 401
        assert (await client.get("/admin")).status_code == 401

        # Regular user
        user_token = create_access_token(regular.id, regular.role, test_settings)
        client.cookies.set(ACCESS_COOKIE_NAME, user_token)
        assert (await client.get("/opt")).json() == {"user": regular.email}
        assert (await client.get("/me")).status_code == 200
        assert (await client.get("/admin")).status_code == 403

        # Inactive user treated as unauthenticated
        inactive_token = create_access_token(inactive.id, inactive.role, test_settings)
        client.cookies.set(ACCESS_COOKIE_NAME, inactive_token)
        assert (await client.get("/me")).status_code == 401

        # Admin user
        admin_token = create_access_token(admin.id, admin.role, test_settings)
        client.cookies.set(ACCESS_COOKIE_NAME, admin_token)
        assert (await client.get("/admin")).status_code == 200


@pytest.mark.asyncio
async def test_daily_quota_enforcement_and_bypasses(db_session: AsyncSession) -> None:
    user = User(
        email="quota@openexam.test",
        password_hash=hash_password("Pass1234!"),
        display_name="Quota User",
        role="user",
        daily_grade_quota=2,
        daily_gen_quota=1,
    )
    admin = User(
        email="admin-quota@openexam.test",
        password_hash=hash_password("Pass1234!"),
        display_name="Admin Quota",
        role="admin",
        daily_grade_quota=1,
        daily_gen_quota=1,
    )
    db_session.add_all([user, admin])
    await db_session.commit()

    byok = BYOKConfig(provider="mock", model="mock-jre-v1", api_key="")

    # Guest without BYOK blocked with 401
    with pytest.raises(HTTPException) as exc:
        await check_llm_access_and_quota(db_session, user=None, byok=None, action="grade")
    assert exc.value.status_code == 401
    assert "BYOK" in str(exc.value.detail)

    # Guest WITH BYOK allowed
    await check_llm_access_and_quota(db_session, user=None, byok=byok, action="grade")
    await check_llm_access_and_quota(db_session, user=None, byok=byok, action="generate")

    # Add 2 non-BYOK grade logs today, 1 BYOK grade log today, 1 yesterday grade log, 1 non-BYOK blueprint today
    now = datetime.now(UTC)
    yesterday = now - timedelta(days=1, hours=1)
    db_session.add_all(
        [
            LLMUsageLog(
                user_id=user.id,
                stage="grader",
                provider_name="mock",
                model_name="mock-jre-v1",
                is_byok=False,
                status="ok",
                created_at=now,
            ),
            LLMUsageLog(
                user_id=user.id,
                stage="grader",
                provider_name="mock",
                model_name="mock-jre-v1",
                is_byok=False,
                status="ok",
                created_at=now,
            ),
            LLMUsageLog(
                user_id=user.id,
                stage="grader",
                provider_name="byok:openai",
                model_name="gpt-4o",
                is_byok=True,
                status="ok",
                created_at=now,
            ),
            LLMUsageLog(
                user_id=user.id,
                stage="grader",
                provider_name="mock",
                model_name="mock-jre-v1",
                is_byok=False,
                status="ok",
                created_at=yesterday,
            ),
            LLMUsageLog(
                user_id=user.id,
                stage="blueprint",
                provider_name="mock",
                model_name="mock-jre-v1",
                is_byok=False,
                status="ok",
                created_at=now,
            ),
            # Admin usage exceeds admin's nominal limit of 1
            LLMUsageLog(
                user_id=admin.id,
                stage="grader",
                provider_name="mock",
                model_name="mock-jre-v1",
                is_byok=False,
                status="ok",
                created_at=now,
            ),
            LLMUsageLog(
                user_id=admin.id,
                stage="grader",
                provider_name="mock",
                model_name="mock-jre-v1",
                is_byok=False,
                status="ok",
                created_at=now,
            ),
        ]
    )
    await db_session.commit()

    quota = await get_user_quota_status(db_session, user)
    assert quota == {"grade_used": 2, "grade_limit": 2, "gen_used": 1, "gen_limit": 1}

    # Regular user hits quota -> 429
    with pytest.raises(HTTPException) as exc_grade:
        await check_llm_access_and_quota(db_session, user=user, byok=None, action="grade")
    assert exc_grade.value.status_code == 429

    with pytest.raises(HTTPException) as exc_gen:
        await check_llm_access_and_quota(db_session, user=user, byok=None, action="generate")
    assert exc_gen.value.status_code == 429

    # Regular user WITH BYOK bypasses quota!
    await check_llm_access_and_quota(db_session, user=user, byok=byok, action="grade")

    # Admin bypasses quota!
    await check_llm_access_and_quota(db_session, user=admin, byok=None, action="grade")

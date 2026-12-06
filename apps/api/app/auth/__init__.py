"""Authentication, RBAC, BYOK header parsing, and daily quota enforcement."""

from app.auth.byok import BYOKConfig, get_byok_config
from app.auth.dependencies import get_current_user, get_optional_user, require_admin
from app.auth.quota import check_llm_access_and_quota, get_user_quota_status
from app.auth.security import (
    ACCESS_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    set_auth_cookies,
    verify_password,
)

__all__ = [
    "ACCESS_COOKIE_NAME",
    "BYOKConfig",
    "REFRESH_COOKIE_NAME",
    "check_llm_access_and_quota",
    "clear_auth_cookies",
    "create_access_token",
    "create_refresh_token",
    "decode_token",
    "get_byok_config",
    "get_current_user",
    "get_optional_user",
    "get_user_quota_status",
    "hash_password",
    "require_admin",
    "set_auth_cookies",
    "verify_password",
]

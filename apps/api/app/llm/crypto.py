"""Fernet encryption at rest and masking helpers for stored LLM API keys."""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.config import Settings, get_settings


def _get_fernet(settings: Settings | None = None) -> Fernet:
    cfg = settings or get_settings()
    return Fernet(cfg.effective_fernet_key)


def encrypt_secret(plaintext: str, settings: Settings | None = None) -> str:
    """Encrypt a secret string using the configured Fernet key."""
    if not plaintext:
        return ""
    token = _get_fernet(settings).encrypt(plaintext.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_secret(ciphertext: str, settings: Settings | None = None) -> str:
    """Decrypt a Fernet-encrypted secret string."""
    if not ciphertext:
        return ""
    raw = _get_fernet(settings).decrypt(ciphertext.encode("utf-8"))
    return raw.decode("utf-8")


def mask_api_key(api_key: str | None) -> str | None:
    """Mask an API key for safe display (e.g. 'sk-...1234'); never expose plaintext."""
    if not api_key:
        return None
    stripped = api_key.strip()
    if not stripped:
        return None
    if len(stripped) <= 8:
        return "****"
    return f"{stripped[:3]}...{stripped[-4:]}"


def mask_encrypted_key(
    ciphertext: str | None,
    settings: Settings | None = None,
) -> str | None:
    """Decrypt an encrypted key solely in memory and return its masked hint."""
    if not ciphertext:
        return None
    try:
        plaintext = decrypt_secret(ciphertext, settings=settings)
    except (InvalidToken, ValueError):
        return "****"
    return mask_api_key(plaintext)


def redact_secret_from_text(text: str, secret: str | None) -> str:
    """Ensure a secret key never appears in error messages or logs."""
    if not text or not secret:
        return text
    return text.replace(secret, "***REDACTED***")

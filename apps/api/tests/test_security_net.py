"""Unit tests for outbound URL SSRF protection and model name validation."""

from __future__ import annotations

import ipaddress

import pytest

from app.security_net import validate_model_name, validate_outbound_url


class TestValidateOutboundURL:
    @pytest.mark.parametrize(
        "blocked_url",
        [
            "http://127.0.0.1/admin",
            "https://127.0.0.1:8000/v1",
            "http://[::1]/secret",
            "http://169.254.169.254/latest/meta-data/",
            "http://[fe80::1]/meta",
            "http://10.0.0.1/internal",
            "http://172.16.0.5/internal",
            "http://192.168.1.1/router",
            "http://0.0.0.0/bind",
            "http://224.0.0.1/multicast",
            "http://[::ffff:127.0.0.1]/mapped",
            "http://[::ffff:169.254.169.254]/mapped-meta",
            "http://localhost/local",
            "https://sub.localhost/local",
            "file:///etc/passwd",
            "ftp://example.com/feed.xml",
            "gopher://example.com/",
            "https://user:pass@example.com/v1",
            "https://example.com\r\nX-Injected: 1",
            "",
            "   ",
        ],
    )
    def test_blocks_unsafe_or_private_urls(self, blocked_url: str) -> None:
        with pytest.raises(ValueError):
            validate_outbound_url(blocked_url)

    def test_blocks_http_when_https_required(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            "app.security_net._resolve_host_ips",
            lambda host, port: [ipaddress.ip_address("93.184.216.34")],
        )
        with pytest.raises(ValueError, match="HTTPS"):
            validate_outbound_url("http://api.example.com/v1", require_https=True)

        assert (
            validate_outbound_url("https://api.example.com/v1", require_https=True)
            == "https://api.example.com/v1"
        )

    def test_blocks_dns_resolving_to_private_or_metadata_ip(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "app.security_net._resolve_host_ips",
            lambda host, port: [
                ipaddress.ip_address("93.184.216.34"),
                ipaddress.ip_address("169.254.169.254"),
            ],
        )
        with pytest.raises(ValueError, match="private|internal|disallowed"):
            validate_outbound_url("https://rebind.example.com/feed.xml")

    def test_allows_public_ip_literal_and_resolved_host(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert validate_outbound_url("https://93.184.216.34/v1") == "https://93.184.216.34/v1"
        monkeypatch.setattr(
            "app.security_net._resolve_host_ips",
            lambda host, port: [ipaddress.ip_address("93.184.216.34")],
        )
        assert (
            validate_outbound_url("http://public.example.hk/rss.xml")
            == "http://public.example.hk/rss.xml"
        )

    def test_allow_private_override_permits_localhost(self) -> None:
        assert (
            validate_outbound_url("http://127.0.0.1:11434/v1", allow_private=True)
            == "http://127.0.0.1:11434/v1"
        )

    def test_fake_ip_tun_allows_public_fqdn_but_blocks_literals_and_internal_domains(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "app.security_net._resolve_host_ips",
            lambda host, port: [ipaddress.ip_address("198.18.21.255")],
        )
        # Public FQDN behind Clash/Surge Fake-IP TUN passes when enabled
        assert (
            validate_outbound_url(
                "https://www.info.gov.hk/gia/rss/general_zh.xml",
                allow_fake_ip_dns=True,
            )
            == "https://www.info.gov.hk/gia/rss/general_zh.xml"
        )
        # Disabled explicitly -> blocked
        with pytest.raises(ValueError):
            validate_outbound_url(
                "https://www.info.gov.hk/gia/rss/general_zh.xml",
                allow_fake_ip_dns=False,
            )
        # Raw 198.18.x.x literal and internal suffixes remain strictly blocked
        with pytest.raises(ValueError):
            validate_outbound_url("https://198.18.21.255/secret", allow_fake_ip_dns=True)
        with pytest.raises(ValueError):
            validate_outbound_url("https://metadata.internal/latest", allow_fake_ip_dns=True)
        with pytest.raises(ValueError):
            validate_outbound_url("https://printer.local/status", allow_fake_ip_dns=True)


class TestValidateModelName:
    @pytest.mark.parametrize(
        "valid_model",
        [
            "gpt-4o",
            "gpt-4.1-mini",
            "claude-3-5-sonnet-latest",
            "gemini-2.5-pro",
            "openai/gpt-4o-mini",
            "deepseek/deepseek-chat:free",
            "qwen2.5:14b-instruct",
            "mock-jre-v1",
        ],
    )
    def test_accepts_valid_model_names(self, valid_model: str) -> None:
        assert validate_model_name(valid_model) == valid_model

    @pytest.mark.parametrize(
        "bad_model",
        [
            "",
            "   ",
            "../foo",
            "models/../../admin",
            "/leading-slash",
            "gemini-2.5-pro?key=stolen",
            "gemini-2.5-pro#fragment",
            "model with spaces",
            "a" * 121,
        ],
    )
    def test_rejects_malicious_or_invalid_model_names(self, bad_model: str) -> None:
        with pytest.raises(ValueError):
            validate_model_name(bad_model)

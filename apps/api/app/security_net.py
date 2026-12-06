"""Network SSRF validation and LLM model identifier validation helpers."""

from __future__ import annotations

import ipaddress
import os
import re
import socket
from urllib.parse import urlsplit

_MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9._:/-]{1,120}$")
_CGNAT_NET = ipaddress.ip_network("100.64.0.0/10")
_FAKE_IP_BENCHMARK_NET = ipaddress.ip_network("198.18.0.0/15")
_INTERNAL_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home.arpa", ".localdomain")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


def _allow_fake_ip_dns_default() -> bool:
    return os.getenv("ALLOW_FAKE_IP_DNS", "true").strip().lower() not in {"0", "false", "no"}


def _is_fake_ip_tun(ip: IPAddress) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return _is_fake_ip_tun(ip.ipv4_mapped)
    return isinstance(ip, ipaddress.IPv4Address) and ip in _FAKE_IP_BENCHMARK_NET


def _is_disallowed_ip(ip: IPAddress, *, allow_fake_ip_tun: bool = False) -> bool:
    """Return True if an IP address is loopback, private, link-local, multicast, reserved, or unspecified."""
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return _is_disallowed_ip(ip.ipv4_mapped, allow_fake_ip_tun=allow_fake_ip_tun)
    if allow_fake_ip_tun and _is_fake_ip_tun(ip):
        return False
    if (
        ip.is_loopback
        or ip.is_private
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        return True
    if isinstance(ip, ipaddress.IPv4Address) and ip in _CGNAT_NET:
        return True
    return False


def _resolve_host_ips(hostname: str, port: int | None) -> list[IPAddress]:
    """Resolve a hostname via system DNS into unique IPv4/IPv6 addresses."""
    infos = socket.getaddrinfo(hostname, port or 443, type=socket.SOCK_STREAM)
    ips: list[IPAddress] = []
    seen: set[str] = set()
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        raw_ip = str(sockaddr[0]).split("%", 1)[0]
        if raw_ip in seen:
            continue
        seen.add(raw_ip)
        ips.append(ipaddress.ip_address(raw_ip))
    return ips


def validate_outbound_url(
    url: str,
    *,
    require_https: bool = False,
    allow_private: bool = False,
    allow_fake_ip_dns: bool | None = None,
) -> str:
    """Validate an outbound HTTP(S) URL against SSRF and unsafe schemes/hosts.

    Rejects:
    - Non-HTTP(S) schemes (or HTTP when require_https=True)
    - Control characters, empty hostnames, and embedded URL credentials
    - Loopback, RFC1918 private, link-local (169.254.0.0/16, fe80::/10),
      CGNAT (100.64.0.0/10), multicast, unspecified, and reserved IP ranges
      unless allow_private=True.
    - When a public multi-label FQDN resolves to RFC2544 Fake-IP TUN range
      (198.18.0.0/15, used by Clash/Surge/Mihomo proxies) and allow_fake_ip_dns
      is enabled, permits the FQDN while still blocking direct 198.18.x.x IP
      literals and internal/local domain suffixes.
    """
    if not isinstance(url, str):
        raise ValueError("Outbound URL must be a string.")
    cleaned = url.strip()
    if not cleaned or _CONTROL_CHARS_RE.search(cleaned):
        raise ValueError("Outbound URL is empty or contains invalid characters.")

    parsed = urlsplit(cleaned)
    scheme = (parsed.scheme or "").lower()
    if require_https:
        if scheme != "https":
            raise ValueError("Outbound URL must use the HTTPS scheme.")
    elif scheme not in {"http", "https"}:
        raise ValueError("Outbound URL must use http or https scheme.")

    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Outbound URL must not embed credentials.")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise ValueError("Outbound URL must include a valid hostname.")

    if not allow_private and (
        hostname == "localhost"
        or any(hostname.endswith(sfx) for sfx in _INTERNAL_SUFFIXES)
    ):
        raise ValueError("Outbound URL resolves to a disallowed private or internal host.")

    # Check if hostname is already an IP literal (direct 198.18.x.x literals are NEVER exempted)
    ip_literal: IPAddress | None = None
    try:
        ip_literal = ipaddress.ip_address(hostname)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if not allow_private and _is_disallowed_ip(ip_literal, allow_fake_ip_tun=False):
            raise ValueError("Outbound URL resolves to a disallowed private or internal IP address.")
        return cleaned

    if allow_private:
        return cleaned

    try:
        resolved_ips = _resolve_host_ips(hostname, parsed.port)
    except (socket.gaierror, OSError, ValueError) as exc:
        raise ValueError("Outbound URL hostname could not be resolved.") from exc

    if not resolved_ips:
        raise ValueError("Outbound URL hostname resolved to no IP addresses.")

    fake_ip_allowed = (
        _allow_fake_ip_dns_default() if allow_fake_ip_dns is None else allow_fake_ip_dns
    ) and ("." in hostname)

    for ip in resolved_ips:
        if _is_disallowed_ip(ip, allow_fake_ip_tun=fake_ip_allowed):
            raise ValueError("Outbound URL resolves to a disallowed private or internal IP address.")

    return cleaned


def validate_model_name(model: str) -> str:
    """Validate an LLM model identifier to prevent URL path/query injection."""
    if not isinstance(model, str):
        raise ValueError("Invalid model name.")
    cleaned = model.strip()
    if (
        not cleaned
        or not _MODEL_NAME_RE.match(cleaned)
        or ".." in cleaned
        or "?" in cleaned
        or "#" in cleaned
        or cleaned.startswith("/")
    ):
        raise ValueError(
            "Invalid model name. Only 1-120 characters from [A-Za-z0-9._:/-] without '..', '?', '#', or leading '/' are allowed."
        )
    return cleaned

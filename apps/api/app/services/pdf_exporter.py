"""Headless Chromium HTML-to-PDF exporter for print-grade exam papers."""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
from pathlib import Path

_MACOS_CANDIDATES: tuple[str, ...] = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
)

_PATH_CANDIDATES: tuple[str, ...] = (
    "chromium",
    "chromium-browser",
    "google-chrome",
    "google-chrome-stable",
)


def _is_executable_file(path_str: str | None) -> str | None:
    if not path_str or not path_str.strip():
        return None
    candidate = Path(path_str.strip())
    if candidate.is_file() and os.access(candidate, os.X_OK):
        return str(candidate)
    return None


def find_chromium_binary(override: str | None = None) -> str | None:
    """Locate an executable Chrome/Chromium/Edge binary across override, env, macOS apps, and PATH."""
    direct = _is_executable_file(override)
    if direct:
        return direct

    env_path = _is_executable_file(os.environ.get("CHROMIUM_EXECUTABLE_PATH"))
    if env_path:
        return env_path

    for mac_path in _MACOS_CANDIDATES:
        found = _is_executable_file(mac_path)
        if found:
            return found

    for bin_name in _PATH_CANDIDATES:
        resolved = shutil.which(bin_name)
        if resolved:
            found = _is_executable_file(resolved)
            if found:
                return found

    return None


async def html_to_pdf_bytes(
    html: str,
    chromium_path: str | None = None,
    timeout_seconds: float = 45.0,
) -> bytes:
    """Render an HTML document to A4 PDF bytes asynchronously via headless Chromium."""
    binary = find_chromium_binary(override=chromium_path)
    if not binary:
        raise RuntimeError(
            "No Chromium/Chrome executable found. Install Google Chrome or Chromium, "
            "or set CHROMIUM_EXECUTABLE_PATH."
        )

    with tempfile.TemporaryDirectory(prefix="openexam-pdf-") as tmp_dir:
        tmp_path = Path(tmp_dir)
        input_html = tmp_path / "paper.html"
        output_pdf = tmp_path / "paper.pdf"
        user_data_dir = tmp_path / "profile"
        user_data_dir.mkdir(exist_ok=True)

        input_html.write_text(html, encoding="utf-8")

        cmd = [
            binary,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={user_data_dir}",
            f"--print-to-pdf={output_pdf}",
            "--print-to-pdf-no-header",
            input_html.as_uri(),
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            _stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_seconds)
        except TimeoutError as exc:
            proc.kill()
            await proc.wait()
            raise RuntimeError(f"Chromium PDF rendering timed out after {timeout_seconds}s") from exc

        if proc.returncode != 0 or not output_pdf.exists():
            err_excerpt = stderr.decode("utf-8", errors="replace").strip()[:600]
            raise RuntimeError(
                f"Chromium PDF export failed (exit={proc.returncode}): {err_excerpt or 'no output produced'}"
            )

        pdf_bytes = output_pdf.read_bytes()
        if not pdf_bytes.startswith(b"%PDF-"):
            raise RuntimeError("Chromium produced invalid output (missing %PDF- header).")

        return pdf_bytes

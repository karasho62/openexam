"""Unit and integration tests for HK JRE print HTML rendering and Chromium PDF export."""

from __future__ import annotations

import pytest

from app.packs.hk_jre.mock_fixtures import get_mock_answer_key, get_mock_paper
from app.packs.hk_jre.pack import HKJREPack
from app.services.pdf_exporter import find_chromium_binary, html_to_pdf_bytes


class TestChromiumDiscovery:
    def test_find_chromium_binary_discovers_local_browser(self) -> None:
        binary = find_chromium_binary()
        assert binary is not None

    def test_find_chromium_binary_returns_none_for_invalid_override_when_env_empty(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("CHROMIUM_EXECUTABLE_PATH", raising=False)
        # Non-existent override falls through to system detection (still finds Chrome if installed)
        # Verify explicit missing path does not falsely return the missing path itself.
        result = find_chromium_binary(override="/nonexistent/path/to/chrome")
        assert result != "/nonexistent/path/to/chrome"


class TestHTMLAndRealPDFExport:
    def test_render_pdf_html_differs_with_include_answers_flag(self) -> None:
        pack = HKJREPack()
        paper = get_mock_paper(difficulty_mode="realistic", as_of_date="2026-12-06", variant=0)
        answer_key = get_mock_answer_key(difficulty_mode="realistic", paper_json=paper)
        verification = pack.verify_paper(paper, difficulty_mode="realistic").model_dump()

        html_q_only = pack.render_pdf_html(
            paper_code="HK-JRE-20261206-01",
            paper_json=paper,
            answer_key_json=answer_key,
            verification_report=verification,
            include_answers=False,
        )
        html_with_ans = pack.render_pdf_html(
            paper_code="HK-JRE-20261206-01",
            paper_json=paper,
            answer_key_json=answer_key,
            verification_report=verification,
            include_answers=True,
        )

        # Cover sheet & structure checks
        assert "JOINT RECRUITMENT EXAMINATION" in html_q_only
        assert "試題卷（僅含試題）" in html_q_only
        assert "練習完成前 請勿查看答案" in html_q_only
        assert "HK-JRE-20261206-01" in html_q_only
        # 300-character Chinese grid boxes (20 x 15 = 300 boxes per grid page)
        assert html_q_only.count('class="grid-cell"') >= 300
        # Should NOT leak model essay / answer key when include_answers=False
        assert "參考答案及評分解析" not in html_q_only

        # With answers enabled
        assert "試題卷（附答案及解析）" in html_with_ans
        assert "參考答案及評分解析" in html_with_ans
        assert len(html_with_ans) > len(html_q_only)

        # Foundation mode renders scaffold blocks and escapes unsafe HTML
        paper_f = get_mock_paper(difficulty_mode="foundation", as_of_date="2026-12-06", variant=1)
        paper_f["english_question"]["title"] += " <script>alert(1)</script>"
        ak_f = get_mock_answer_key(difficulty_mode="foundation", paper_json=paper_f)
        ver_f = pack.verify_paper(paper_f, difficulty_mode="foundation").model_dump()
        html_f = pack.render_pdf_html(
            paper_code="HK-JRE-20261206-02",
            paper_json=paper_f,
            answer_key_json=ak_f,
            verification_report=ver_f,
            include_answers=False,
        )
        assert "作答框架提示" in html_f
        assert "Writing Scaffold" in html_f
        assert "<script>alert(1)</script>" not in html_f
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_f

    async def test_html_to_pdf_bytes_generates_real_pdfs_for_both_modes(self) -> None:
        pack = HKJREPack()
        paper = get_mock_paper(difficulty_mode="realistic", as_of_date="2026-12-06", variant=0)
        answer_key = get_mock_answer_key(difficulty_mode="realistic", paper_json=paper)
        verification = pack.verify_paper(paper, difficulty_mode="realistic").model_dump()

        html_q_only = pack.render_pdf_html(
            paper_code="HK-JRE-20261206-01",
            paper_json=paper,
            answer_key_json=answer_key,
            verification_report=verification,
            include_answers=False,
        )
        html_with_ans = pack.render_pdf_html(
            paper_code="HK-JRE-20261206-01",
            paper_json=paper,
            answer_key_json=answer_key,
            verification_report=verification,
            include_answers=True,
        )

        pdf_q_only = await html_to_pdf_bytes(html_q_only)
        pdf_with_ans = await html_to_pdf_bytes(html_with_ans)

        assert pdf_q_only.startswith(b"%PDF-")
        assert pdf_with_ans.startswith(b"%PDF-")
        assert len(pdf_q_only) > 10_000
        assert len(pdf_with_ans) > len(pdf_q_only)

    async def test_html_to_pdf_bytes_raises_clear_error_when_chromium_missing(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "app.services.pdf_exporter.find_chromium_binary", lambda override=None: None
        )
        with pytest.raises(RuntimeError, match="Chromium|Chrome"):
            await html_to_pdf_bytes("<html><body>Hello</body></html>")

    async def test_pdf_exporter_uses_security_flags_lru_cache_and_cleans_up_on_cancel(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import asyncio

        from app.services import pdf_exporter

        pdf_exporter.clear_pdf_cache()
        captured_cmds: list[tuple[str, ...]] = []

        class _FakeProc:
            def __init__(self, out_pdf_path: str | None = None, hang: bool = False) -> None:
                self.returncode: int | None = None
                self.killed = False
                self.waited = False
                self._out_pdf_path = out_pdf_path
                self._hang = hang

            async def communicate(self) -> tuple[bytes, bytes]:
                if self._hang:
                    await asyncio.sleep(30)
                if self._out_pdf_path:
                    from pathlib import Path

                    Path(self._out_pdf_path).write_bytes(b"%PDF-1.4 fake-pdf-bytes")
                self.returncode = 0
                return b"", b""

            def kill(self) -> None:
                self.killed = True
                self.returncode = -9

            async def wait(self) -> int:
                self.waited = True
                return self.returncode or 0

        created_procs: list[_FakeProc] = []
        hang_next = False

        async def _fake_exec(*cmd: str, **_kwargs):  # type: ignore[no-untyped-def]
            captured_cmds.append(cmd)
            out_path = next(
                (arg.split("=", 1)[1] for arg in cmd if arg.startswith("--print-to-pdf=")),
                None,
            )
            proc = _FakeProc(out_pdf_path=out_path, hang=hang_next)
            created_procs.append(proc)
            return proc

        monkeypatch.setattr(pdf_exporter, "find_chromium_binary", lambda override=None: "/usr/bin/fake-chrome")
        monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

        html = "<html><body><h1>Cache &amp; Flags Test</h1></body></html>"
        out1 = await html_to_pdf_bytes(html)
        out2 = await html_to_pdf_bytes(html)
        assert out1 == b"%PDF-1.4 fake-pdf-bytes"
        assert out2 == out1
        # Second call MUST hit LRU cache (only 1 Chromium invocation!)
        assert len(captured_cmds) == 1
        assert "--disable-javascript" in captured_cmds[0]
        assert "--proxy-server=http://127.0.0.1:0" in captured_cmds[0]

        # Cancellation / timeout MUST kill and await process in finally block
        hang_next = True
        task = asyncio.create_task(html_to_pdf_bytes("<html><body>Cancel me</body></html>"))
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert created_procs[-1].killed is True
        assert created_procs[-1].waited is True
        pdf_exporter.clear_pdf_cache()

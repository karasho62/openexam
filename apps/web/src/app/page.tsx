"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Download,
  FileText,
  Layers,
  RefreshCw,
  Search,
  Sparkles,
} from "lucide-react";
import { api, ApiError, getPaperPdfUrl } from "@/lib/api";
import { formatDateHK, TENSION_LIST } from "@/lib/exam-utils";
import type { ExamPaperSummary } from "@/lib/types";
import { TensionBadge } from "@/components/TensionBadge";
import { GeneratePaperModal } from "@/components/GeneratePaperModal";

export default function DailyPapersHubPage() {
  const [papers, setPapers] = useState<ExamPaperSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [modeFilter, setModeFilter] = useState<"" | "realistic" | "foundation">("");
  const [tensionFilter, setTensionFilter] = useState<string>("");
  const [generateOpen, setGenerateOpen] = useState(false);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedQuery(query.trim()), 260);
    return () => clearTimeout(t);
  }, [query]);

  const fetchPapers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listPapers({
        pack_id: "hk-jre",
        mode: modeFilter || undefined,
        tension: tensionFilter || undefined,
        q: debouncedQuery || undefined,
        limit: 30,
      });
      setPapers(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "載入每日模擬試卷時發生錯誤，請確認後端服務狀態。"
      );
    } finally {
      setLoading(false);
    }
  }, [modeFilter, tensionFilter, debouncedQuery]);

  useEffect(() => {
    void fetchPapers();
  }, [fetchPapers]);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      {/* Editorial Hero */}
      <section className="relative overflow-hidden rounded-lg border border-[#E6E3DA] bg-white p-6 shadow-[0_1px_3px_rgba(15,41,66,0.04)] sm:p-8">
        <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
          <div className="max-w-3xl">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-sm border border-[#C5D5E6] bg-[#EAF0F6] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#0F2942]">
                <Layers className="h-3 w-3" />
                EXAM PACK: hk-jre (ACTIVE)
              </span>
              <span className="inline-flex items-center gap-1 rounded-sm border border-[#BBF7D0] bg-[#ECFDF5] px-2.5 py-0.5 text-[11px] font-medium text-[#166534]">
                <CheckCircle2 className="h-3 w-3" />
                確定性 AST 數值校驗閘門
              </span>
              <span className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] px-2.5 py-0.5 text-[11px] text-[#525B65]">
                訪客免登入閱讀 · 支援自帶 BYOK 批改
              </span>
            </div>

            <h1 className="font-editorial text-2xl font-bold tracking-tight text-[#0F2942] sm:text-3xl">
              香港公務員 JRE 每日公共政策模擬試卷庫
            </h1>
            <p className="mt-2.5 text-sm leading-relaxed text-[#525B65]">
              每日自動追蹤香港政府公報、主流新聞及社評，聚類六大核心政策張力，編製貼近實戰的雙語模擬試卷（中文政策論述 + 英文多檔案個案分析）。每份試卷均於發佈前通過數學加總與比率一致性校驗，並支援可擴展 Exam Pack 架構。
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2.5">
            <Link
              href="/radar"
              className="inline-flex items-center gap-1.5 rounded-md border border-[#D5D0C3] bg-[#FAF9F5] px-4 py-2.5 text-xs font-semibold text-[#0F2942] transition hover:bg-[#F3F1EA]"
            >
              瀏覽今日政策雷達
            </Link>
            <button
              type="button"
              onClick={() => setGenerateOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-4 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-[#163B5E]"
            >
              <Sparkles className="h-3.5 w-3.5" />
              生成新模擬卷
            </button>
          </div>
        </div>
      </section>

      {/* Filter Bar */}
      <section className="mt-6 rounded-lg border border-[#E6E3DA] bg-white p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          {/* Search Input */}
          <div className="relative flex-1 max-w-md">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#78808A]" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="搜尋試卷編號、中英文議題關鍵字..."
              className="w-full rounded-md border border-[#D5D0C3] bg-[#FAF9F5] py-2 pl-9 pr-3 text-sm text-[#1C232B] placeholder:text-[#78808A] focus:border-[#0F2942] focus:bg-white focus:outline-none"
            />
          </div>

          {/* Mode Toggle */}
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-[#78808A]">模式：</span>
            {(
              [
                { value: "", label: "全部模式" },
                { value: "realistic", label: "實戰 Realistic" },
                { value: "foundation", label: "基礎 Foundation" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.value || "all"}
                type="button"
                onClick={() => setModeFilter(opt.value)}
                className={`rounded-md border px-3 py-1.5 text-xs font-medium transition ${
                  modeFilter === opt.value
                    ? "border-[#0F2942] bg-[#0F2942] text-white"
                    : "border-[#E6E3DA] bg-[#FAF9F5] text-[#525B65] hover:border-[#0F2942]/40 hover:text-[#0F2942]"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {/* 6 Policy Tension Filter Chips */}
        <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-[#F0EDE5] pt-3">
          <span className="mr-1 text-xs font-medium text-[#78808A]">
            政策張力：
          </span>
          <button
            type="button"
            onClick={() => setTensionFilter("")}
            className={`rounded-sm border px-2.5 py-1 text-xs font-medium transition ${
              tensionFilter === ""
                ? "border-[#0F2942] bg-[#0F2942] text-white"
                : "border-[#E6E3DA] bg-[#FAF9F5] text-[#525B65] hover:text-[#0F2942]"
            }`}
          >
            全部 ({total})
          </button>
          {TENSION_LIST.map((t) => {
            const active = tensionFilter === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTensionFilter(active ? "" : t.id)}
                className={`inline-flex items-center gap-1.5 rounded-sm border px-2.5 py-1 text-xs font-medium transition ${
                  active
                    ? "border-[#0F2942] bg-[#0F2942] text-white"
                    : "border-[#E6E3DA] bg-white text-[#525B65] hover:border-[#0F2942]/40 hover:text-[#0F2942]"
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    active ? "bg-white" : t.dotClass
                  }`}
                />
                {t.nameZh}
              </button>
            );
          })}
        </div>
      </section>

      {/* Error State */}
      {error && (
        <div className="mt-6 flex items-start justify-between gap-4 rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-4 text-sm text-[#B91C1C]">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <p className="font-semibold">未能載入試卷列表</p>
              <p className="mt-0.5 text-xs opacity-90">{error}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => void fetchPapers()}
            className="inline-flex shrink-0 items-center gap-1 rounded border border-[#FECACA] bg-white px-2.5 py-1 text-xs font-medium text-[#B91C1C] hover:bg-[#FEE2E2]"
          >
            <RefreshCw className="h-3 w-3" />
            重試
          </button>
        </div>
      )}

      {/* Papers Grid */}
      <section className="mt-6">
        {loading ? (
          <div className="grid gap-4 md:grid-cols-2">
            {[1, 2, 3, 4].map((n) => (
              <div
                key={n}
                className="h-60 animate-pulse rounded-lg border border-[#E6E3DA] bg-white p-5"
              >
                <div className="h-4 w-36 rounded bg-[#EDEAE1]" />
                <div className="mt-4 h-6 w-4/5 rounded bg-[#EDEAE1]" />
                <div className="mt-2 h-4 w-2/3 rounded bg-[#F3F1EA]" />
                <div className="mt-6 flex gap-2">
                  <div className="h-6 w-24 rounded bg-[#F3F1EA]" />
                  <div className="h-6 w-28 rounded bg-[#F3F1EA]" />
                </div>
              </div>
            ))}
          </div>
        ) : papers.length === 0 ? (
          <div className="rounded-lg border border-dashed border-[#D5D0C3] bg-white px-6 py-14 text-center">
            <FileText className="mx-auto h-9 w-9 text-[#B8B2A3]" />
            <h3 className="mt-3 font-editorial text-base font-bold text-[#0F2942]">
              暫無符合條件的模擬試卷
            </h3>
            <p className="mt-1 text-xs text-[#525B65]">
              你可以清除篩選條件，或立即根據今日香港政策熱點生成全新雙語模擬卷。
            </p>
            <div className="mt-4 flex items-center justify-center gap-2.5">
              {(query || modeFilter || tensionFilter) && (
                <button
                  type="button"
                  onClick={() => {
                    setQuery("");
                    setModeFilter("");
                    setTensionFilter("");
                  }}
                  className="rounded-md border border-[#D5D0C3] bg-white px-3.5 py-2 text-xs font-medium text-[#0F2942] hover:bg-[#FAF9F5]"
                >
                  重設篩選
                </button>
              )}
              <button
                type="button"
                onClick={() => setGenerateOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163B5E]"
              >
                <Sparkles className="h-3.5 w-3.5" />
                生成新模擬卷
              </button>
            </div>
          </div>
        ) : (
          <div className="grid gap-5 md:grid-cols-2">
            {papers.map((paper) => (
              <article
                key={paper.id}
                className="group flex flex-col justify-between rounded-lg border border-[#E6E3DA] bg-white p-5 shadow-[0_1px_2px_rgba(15,41,66,0.03)] transition hover:border-[#0F2942]/40 hover:shadow-[0_4px_14px_rgba(15,41,66,0.06)]"
              >
                <div>
                  {/* Meta Header */}
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="rounded-sm bg-[#FAF9F5] border border-[#E6E3DA] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#0F2942]">
                        {paper.paper_code}
                      </span>
                      <span
                        className={`rounded-sm border px-2 py-0.5 text-[11px] font-medium ${
                          paper.difficulty_mode === "realistic"
                            ? "border-[#C5D5E6] bg-[#EAF0F6] text-[#0F2942]"
                            : "border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]"
                        }`}
                      >
                        {paper.difficulty_mode === "realistic"
                          ? "實戰模式 · Realistic"
                          : "基礎框架 · Foundation"}
                      </span>
                    </div>
                    <time className="text-xs text-[#78808A] tabular-nums">
                      {formatDateHK(paper.created_at)}
                    </time>
                  </div>

                  {/* Bilingual Titles */}
                  <Link
                    href={`/papers/${paper.id}`}
                    className="mt-3 block group-hover:text-[#163B5E]"
                  >
                    <h2 className="font-editorial text-lg font-bold leading-snug text-[#0F2942] transition group-hover:text-[#163B5E]">
                      {paper.title_zh}
                    </h2>
                    <p className="mt-1 text-xs leading-relaxed text-[#525B65]">
                      {paper.title_en}
                    </p>
                  </Link>

                  {/* Tensions + Verification Badge */}
                  <div className="mt-4 flex flex-wrap items-center gap-1.5">
                    {paper.tension_archetypes.map((tId) => (
                      <TensionBadge key={`${paper.id}-${tId}`} tensionId={tId} />
                    ))}
                    {paper.verification_passed ? (
                      <span className="inline-flex items-center gap-1 rounded-sm border border-[#A7F3D0] bg-[#ECFDF5] px-2 py-0.5 text-xs font-medium text-[#166534] tabular-nums">
                        <CheckCircle2 className="h-3 w-3" />✓{" "}
                        {paper.verification_checks_count} 項數值校驗通過
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-sm border border-[#FDE68A] bg-[#FFFBEB] px-2 py-0.5 text-xs font-medium text-[#B45309]">
                        待覆核校驗
                      </span>
                    )}
                  </div>
                </div>

                {/* Action Footer */}
                <div className="mt-5 flex flex-wrap items-center justify-between gap-2.5 border-t border-[#F0EDE5] pt-4">
                  <Link
                    href={`/papers/${paper.id}`}
                    className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-[#163B5E]"
                  >
                    進入模擬考場
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>

                  <div className="flex flex-wrap items-center gap-2">
                    <a
                      href={getPaperPdfUrl(paper.id, false)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 rounded-md border border-[#D5D0C3] bg-[#FAF9F5] px-2.5 py-1.5 text-[11px] font-medium text-[#0F2942] hover:bg-[#F3F1EA]"
                    >
                      <Download className="h-3 w-3" />
                      純試題 PDF
                    </a>
                    <a
                      href={getPaperPdfUrl(paper.id, true)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 rounded-md border border-[#D5D0C3] bg-white px-2.5 py-1.5 text-[11px] font-medium text-[#525B65] hover:border-[#0F2942]/40 hover:text-[#0F2942]"
                    >
                      <Download className="h-3 w-3" />
                      含答案解析 PDF
                    </a>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      <GeneratePaperModal
        open={generateOpen}
        onClose={() => setGenerateOpen(false)}
      />
    </div>
  );
}

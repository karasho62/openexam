"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  Loader2,
  Play,
  Plus,
  RefreshCw,
  Trash2,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { formatDateTimeHK, safeExternalUrl } from "@/lib/exam-utils";
import type { CrawlRunResponse, NewsSourceOut } from "@/lib/types";

export function SourcesTab() {
  const [sources, setSources] = useState<NewsSourceOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Crawl state
  const [crawling, setCrawling] = useState(false);
  const [crawlResult, setCrawlResult] = useState<CrawlRunResponse | null>(null);

  // Add source form
  const [showAdd, setShowAdd] = useState(false);
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [language, setLanguage] = useState("zh-HK");
  const [category, setCategory] = useState("media");
  const [savingAdd, setSavingAdd] = useState(false);

  const loadSources = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.adminListSources("hk-jre");
      setSources(res.items);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "載入香港媒體與政策源失敗。"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSources();
  }, [loadSources]);

  const handleToggle = async (src: NewsSourceOut) => {
    try {
      const updated = await api.adminUpdateSource(src.id, {
        is_enabled: !src.is_enabled,
      });
      setSources((prev) =>
        prev.map((item) => (item.id === src.id ? updated : item))
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "切換啟用狀態失敗。");
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm("確定刪除此新聞／政策來源？")) return;
    try {
      await api.adminDeleteSource(id);
      setSources((prev) => prev.filter((item) => item.id !== id));
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "刪除來源失敗。");
    }
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingAdd(true);
    setError(null);
    try {
      const created = await api.adminCreateSource({
        pack_id: "hk-jre",
        name: name.trim(),
        url: url.trim(),
        source_type: "rss",
        language,
        category,
        is_enabled: true,
      });
      setSources((prev) => [created, ...prev]);
      setName("");
      setUrl("");
      setShowAdd(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "新增自訂 RSS 源失敗。");
    } finally {
      setSavingAdd(false);
    }
  };

  const handleRunCrawl = async () => {
    setCrawling(true);
    setError(null);
    setCrawlResult(null);
    try {
      const res = await api.adminRunCrawl({ pack_id: "hk-jre", cluster: true });
      setCrawlResult(res);
      await loadSources();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "執行全量抓取與聚類失敗。"
      );
    } finally {
      setCrawling(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E6E3DA] bg-white p-4">
        <div>
          <h2 className="font-editorial text-base font-bold text-[#0F2942]">
            香港新聞、政府公報與政策評論源 ({sources.length})
          </h2>
          <p className="text-xs text-[#525B65]">
            遵循 robots.txt 與網域限速抓取公開 RSS／Atom 摘要，用於每日熱點聚類
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowAdd((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#D5D0C3] bg-[#FAF9F5] px-3 py-2 text-xs font-semibold text-[#0F2942] hover:bg-[#F3F1EA]"
          >
            <Plus className="h-3.5 w-3.5" />
            新增自訂 RSS 源
          </button>
          <button
            type="button"
            disabled={crawling}
            onClick={() => void handleRunCrawl()}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163B5E] disabled:opacity-50"
          >
            {crawling ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            {crawling ? "正在抓取與聚類..." : "立即執行全量抓取與聚類"}
          </button>
        </div>
      </div>

      {/* Live Crawl Result */}
      {crawlResult && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#A7F3D0] bg-[#ECFDF5] px-4 py-3 text-xs text-[#166534]">
          <div className="flex items-center gap-2 font-medium">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>
              全量抓取與聚類完成（Job #{crawlResult.job.id} ·{" "}
              {crawlResult.job.status}）：新增{" "}
              <strong className="tabular-nums">
                {crawlResult.fetched_articles}
              </strong>{" "}
              篇新聞條目，生成{" "}
              <strong className="tabular-nums">
                {crawlResult.created_clusters}
              </strong>{" "}
              個政策熱點聚類。
            </span>
          </div>
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-xs text-[#B91C1C]">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Add Custom Source Form */}
      {showAdd && (
        <form
          onSubmit={handleAdd}
          className="rounded-lg border border-[#C5D5E6] bg-[#FAF9F5] p-4 space-y-3"
        >
          <div className="text-xs font-bold text-[#0F2942]">
            新增自訂 RSS / Atom 資訊源
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="來源名稱（如：香港立法會新聞）"
              className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 text-xs focus:border-[#0F2942] focus:outline-none"
            />
            <input
              type="url"
              required
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://example.hk/rss.xml"
              className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 font-mono text-xs focus:border-[#0F2942] focus:outline-none sm:col-span-2 lg:col-span-1"
            />
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 text-xs"
            >
              <option value="zh-HK">zh-HK (繁體中文)</option>
              <option value="en">en (English)</option>
            </select>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 text-xs"
            >
              <option value="gov">gov (政府公報)</option>
              <option value="public">public (公共機構)</option>
              <option value="media">media (本地媒體)</option>
              <option value="editorial">editorial (社評專欄)</option>
              <option value="custom">custom (自訂來源)</option>
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowAdd(false)}
              className="rounded border border-[#D5D0C3] bg-white px-3 py-1.5 text-xs text-[#525B65]"
            >
              取消
            </button>
            <button
              type="submit"
              disabled={savingAdd}
              className="inline-flex items-center gap-1 rounded bg-[#0F2942] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#163B5E]"
            >
              {savingAdd && <Loader2 className="h-3 w-3 animate-spin" />}
              儲存來源
            </button>
          </div>
        </form>
      )}

      {/* Sources Table */}
      <div className="overflow-hidden rounded-lg border border-[#E6E3DA] bg-white">
        <div className="flex items-center justify-between border-b border-[#E6E3DA] bg-[#FAF9F5] px-4 py-2.5 text-xs text-[#525B65]">
          <span className="tabular-nums">
            已啟用 {sources.filter((s) => s.is_enabled).length} /{" "}
            {sources.length} 個來源
          </span>
          <button
            type="button"
            onClick={() => void loadSources()}
            className="inline-flex items-center gap-1 text-[#0F2942] hover:underline"
          >
            <RefreshCw className={`h-3 w-3 ${loading ? "animate-spin" : ""}`} />
            刷新
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#E6E3DA] bg-[#F6F4EE] text-[#0F2942]">
                <th className="px-4 py-2.5 font-semibold">啟用</th>
                <th className="px-4 py-2.5 font-semibold">來源名稱</th>
                <th className="px-4 py-2.5 font-semibold">分類 / 語言</th>
                <th className="px-4 py-2.5 font-semibold">最近抓取狀態</th>
                <th className="px-4 py-2.5 font-semibold">抓取時間</th>
                <th className="px-4 py-2.5 text-right font-semibold">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDEAE1]">
              {loading && sources.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-[#78808A]">
                    載入中...
                  </td>
                </tr>
              ) : (
                sources.map((src) => (
                  <tr key={src.id} className="hover:bg-[#FAF9F5]/70">
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => void handleToggle(src)}
                        className={`relative inline-flex h-5 w-9 items-center rounded-full transition ${
                          src.is_enabled ? "bg-[#166534]" : "bg-[#D5D0C3]"
                        }`}
                        aria-label={`切換 ${src.name} 狀態`}
                      >
                        <span
                          className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition ${
                            src.is_enabled ? "translate-x-4.5" : "translate-x-1"
                          }`}
                        />
                      </button>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-[#0F2942]">
                        {src.name}
                      </div>
                      {(() => {
                        const safeHref = safeExternalUrl(src.url);
                        if (!safeHref) {
                          return (
                            <span className="block max-w-xs truncate font-mono text-[11px] text-[#78808A]">
                              {src.url}
                            </span>
                          );
                        }
                        return (
                          <a
                            href={safeHref}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex max-w-xs items-center gap-1 truncate font-mono text-[11px] text-[#78808A] hover:text-[#0F2942]"
                          >
                            <span className="truncate">{src.url}</span>
                            <ExternalLink className="h-2.5 w-2.5 shrink-0" />
                          </a>
                        );
                      })()}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] px-1.5 py-0.5 font-mono text-[10px] uppercase text-[#0F2942]">
                        {src.category}
                      </span>{" "}
                      <span className="font-mono text-[11px] text-[#78808A]">
                        {src.language}
                      </span>
                    </td>
                    <td className="px-4 py-3 max-w-[200px] truncate text-[11px] text-[#525B65]">
                      {src.last_status || "尚未抓取"}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-[11px] text-[#78808A] tabular-nums">
                      {formatDateTimeHK(src.last_fetched_at)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => void handleDelete(src.id)}
                        className="rounded p-1 text-[#78808A] hover:bg-[#FEF2F2] hover:text-[#B91C1C]"
                        title="刪除來源"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

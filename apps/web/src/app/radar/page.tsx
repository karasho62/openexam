"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Loader2,
  Newspaper,
  Play,
  Radar,
  RefreshCw,
  Sparkles,
  Users,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import {
  formatDateTimeHK,
  safeExternalUrl,
  TENSION_LIST,
} from "@/lib/exam-utils";
import type { NewsArticleOut, PolicyClusterOut } from "@/lib/types";
import { TensionBadge } from "@/components/TensionBadge";
import { GeneratePaperModal } from "@/components/GeneratePaperModal";

export default function PolicyRadarPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const [activeTab, setActiveTab] = useState<"clusters" | "articles">("clusters");
  const [clusters, setClusters] = useState<PolicyClusterOut[]>([]);
  const [availableDates, setAvailableDates] = useState<string[]>([]);
  const [selectedDate, setSelectedDate] = useState<string>("");
  const [tensionFilter, setTensionFilter] = useState<string>("");
  const [expandedClusterIds, setExpandedClusterIds] = useState<Record<number, boolean>>({});

  const [articles, setArticles] = useState<NewsArticleOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [crawling, setCrawling] = useState(false);
  const [crawlFeedback, setCrawlFeedback] = useState<string | null>(null);

  const [generateCluster, setGenerateCluster] = useState<PolicyClusterOut | null>(null);
  const [generateOpen, setGenerateOpen] = useState(false);

  const loadClusters = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getRadarClusters({
        pack_id: "hk-jre",
        date: selectedDate || undefined,
        tension: tensionFilter || undefined,
        limit: 30,
      });
      setClusters(res.items);
      setAvailableDates(res.available_dates ?? []);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "載入政策雷達資料失敗，請確認後端服務。"
      );
    } finally {
      setLoading(false);
    }
  }, [selectedDate, tensionFilter]);

  const loadArticles = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getRadarArticles({ pack_id: "hk-jre", limit: 60 });
      setArticles(res.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "載入最新新聞條目失敗，請確認後端服務。"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (activeTab === "clusters") {
      void loadClusters();
    } else {
      void loadArticles();
    }
  }, [activeTab, loadClusters, loadArticles]);

  const toggleExpand = (id: number) => {
    setExpandedClusterIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const handleAdminCrawl = async () => {
    setCrawling(true);
    setError(null);
    setCrawlFeedback(null);
    try {
      const res = await api.adminRunCrawl({ pack_id: "hk-jre", cluster: true });
      setCrawlFeedback(
        `已抓取 ${res.fetched_articles} 篇，聚類 ${res.created_clusters} 個熱點`
      );
      if (activeTab === "clusters") {
        await loadClusters();
      } else {
        await loadArticles();
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "抓取今日香港熱點失敗，請確認管理員權限與後端服務。"
      );
    } finally {
      setCrawling(false);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      {/* Header */}
      <section className="rounded-lg border border-[#E6E3DA] bg-white p-6 shadow-[0_1px_2px_rgba(15,41,66,0.03)]">
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-sm border border-[#C5D5E6] bg-[#EAF0F6] px-2.5 py-0.5 text-[11px] font-semibold text-[#0F2942]">
              <Radar className="h-3.5 w-3.5" />
              DAILY HK POLICY RADAR
            </div>
            <h1 className="mt-2 font-editorial text-2xl font-bold text-[#0F2942]">
              每日香港公共政策雷達
            </h1>
            <p className="mt-1.5 max-w-3xl text-sm text-[#525B65]">
              自動彙整香港政府新聞公報、RTHK、SCMP、明報等本地媒體公開 RSS 摘要，歸納高張力政策熱點並評估 JRE 可考性分數，一鍵轉化為雙語模擬試卷。
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {isAdmin && (
              <button
                type="button"
                disabled={crawling}
                onClick={() => void handleAdminCrawl()}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#166534] px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-[#14532D] disabled:opacity-50"
              >
                {crawling ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Play className="h-3.5 w-3.5" />
                )}
                {crawling ? "正在抓取與聚類..." : "立即抓取今日香港熱點"}
              </button>
            )}
            <button
              type="button"
              onClick={() => setActiveTab("clusters")}
              className={`inline-flex items-center gap-1.5 rounded-md border px-3.5 py-2 text-xs font-semibold transition ${
                activeTab === "clusters"
                  ? "border-[#0F2942] bg-[#0F2942] text-white"
                  : "border-[#D5D0C3] bg-[#FAF9F5] text-[#525B65] hover:text-[#0F2942]"
              }`}
            >
              <Radar className="h-3.5 w-3.5" />
              政策熱點聚類
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("articles")}
              className={`inline-flex items-center gap-1.5 rounded-md border px-3.5 py-2 text-xs font-semibold transition ${
                activeTab === "articles"
                  ? "border-[#0F2942] bg-[#0F2942] text-white"
                  : "border-[#D5D0C3] bg-[#FAF9F5] text-[#525B65] hover:text-[#0F2942]"
              }`}
            >
              <Newspaper className="h-3.5 w-3.5" />
              原始新聞條目
            </button>
          </div>
        </div>

        {/* Cluster Filter Controls */}
        {activeTab === "clusters" && (
          <div className="mt-5 flex flex-col gap-3 border-t border-[#F0EDE5] pt-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-xs font-medium text-[#78808A]">
                張力篩選：
              </span>
              <button
                type="button"
                onClick={() => setTensionFilter("")}
                className={`rounded-sm border px-2.5 py-1 text-xs font-medium ${
                  tensionFilter === ""
                    ? "border-[#0F2942] bg-[#0F2942] text-white"
                    : "border-[#E6E3DA] bg-[#FAF9F5] text-[#525B65] hover:text-[#0F2942]"
                }`}
              >
                全部
              </button>
              {TENSION_LIST.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() =>
                    setTensionFilter(tensionFilter === t.id ? "" : t.id)
                  }
                  className={`rounded-sm border px-2.5 py-1 text-xs font-medium ${
                    tensionFilter === t.id
                      ? "border-[#0F2942] bg-[#0F2942] text-white"
                      : "border-[#E6E3DA] bg-white text-[#525B65] hover:border-[#0F2942]/40"
                  }`}
                >
                  {t.nameZh}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2">
              <Calendar className="h-4 w-4 text-[#78808A]" />
              <select
                value={selectedDate}
                onChange={(e) => setSelectedDate(e.target.value)}
                aria-label="選擇聚類日期"
                className="rounded-md border border-[#D5D0C3] bg-[#FAF9F5] px-3 py-1.5 text-xs font-medium text-[#0F2942] focus:border-[#0F2942] focus:outline-none tabular-nums"
              >
                <option value="">所有日期</option>
                {availableDates.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}
      </section>

      {crawlFeedback && (
        <div className="mt-6 flex items-center gap-2 rounded-lg border border-[#A7F3D0] bg-[#ECFDF5] px-4 py-3 text-xs font-medium text-[#166534]">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{crawlFeedback}</span>
        </div>
      )}

      {error && (
        <div className="mt-6 flex items-center justify-between rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-4 text-xs text-[#B91C1C]">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() =>
              activeTab === "clusters" ? void loadClusters() : void loadArticles()
            }
            className="inline-flex items-center gap-1 rounded border border-[#FECACA] bg-white px-2.5 py-1 font-medium"
          >
            <RefreshCw className="h-3 w-3" />
            重試
          </button>
        </div>
      )}

      {/* Main Content */}
      {loading ? (
        <div className="mt-6 space-y-4">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="h-44 animate-pulse rounded-lg border border-[#E6E3DA] bg-white p-5"
            />
          ))}
        </div>
      ) : activeTab === "clusters" ? (
        <section className="mt-6 space-y-4">
          {clusters.length === 0 ? (
            <div className="rounded-lg border border-dashed border-[#D5D0C3] bg-white p-12 text-center">
              <Radar className="mx-auto h-8 w-8 text-[#B8B2A3]" />
              <h3 className="mt-3 font-editorial text-base font-bold text-[#0F2942]">
                暫無已聚類的政策熱點
              </h3>
              <p className="mt-1 text-xs text-[#525B65]">
                管理員可於「管理控制台 → 香港媒體與政策源」觸發全量抓取與聚類，或切換其他日期篩選。
              </p>
            </div>
          ) : (
            clusters.map((cluster) => {
              const expanded = Boolean(expandedClusterIds[cluster.id]);
              const scoreClamped = Math.max(0, Math.min(100, cluster.score));
              return (
                <article
                  key={cluster.id}
                  className="rounded-lg border border-[#E6E3DA] bg-white p-5 shadow-[0_1px_2px_rgba(15,41,66,0.03)]"
                >
                  <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
                    <div className="flex-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <TensionBadge
                          tensionId={cluster.tension_archetype}
                          showSubtext
                        />
                        <span className="font-mono text-xs text-[#78808A] tabular-nums">
                          {cluster.cluster_date}
                        </span>
                        <span
                          className={`rounded-sm border px-2 py-0.5 text-[11px] font-medium ${
                            cluster.status === "used"
                              ? "border-[#D5D0C3] bg-[#F3F1EA] text-[#525B65]"
                              : "border-[#A7F3D0] bg-[#ECFDF5] text-[#166534]"
                          }`}
                        >
                          {cluster.status === "used" ? "已出卷" : "待命熱點"}
                        </span>
                      </div>

                      <h2 className="mt-2.5 font-editorial text-lg font-bold text-[#0F2942]">
                        {cluster.title_zh}
                      </h2>
                      <p className="mt-0.5 text-xs text-[#525B65]">
                        {cluster.title_en}
                      </p>

                      <p className="mt-3 text-sm leading-relaxed text-[#1C232B]">
                        {cluster.policy_summary}
                      </p>

                      {/* Stakeholders */}
                      {cluster.stakeholders.length > 0 && (
                        <div className="mt-3 flex flex-wrap items-center gap-1.5">
                          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#78808A]">
                            <Users className="h-3 w-3" />
                            關鍵持份者：
                          </span>
                          {cluster.stakeholders.map((st, idx) => (
                            <span
                              key={`${cluster.id}-st-${idx}`}
                              className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] px-2 py-0.5 text-[11px] text-[#1C232B]"
                            >
                              {st}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>

                    {/* Right Column: Score Bar & Generate CTA */}
                    <div className="flex shrink-0 flex-col justify-between gap-3 rounded-md border border-[#E6E3DA] bg-[#FAF9F5] p-4 lg:w-64">
                      <div>
                        <div className="flex items-baseline justify-between">
                          <span className="text-xs font-medium text-[#525B65]">
                            JRE 可考性評分
                          </span>
                          <span className="font-editorial text-xl font-bold text-[#0F2942] tabular-nums">
                            {scoreClamped}
                            <span className="text-xs font-normal text-[#78808A]">
                              {" "}
                              / 100
                            </span>
                          </span>
                        </div>
                        <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-[#E6E3DA]">
                          <div
                            className={`h-full rounded-full ${
                              scoreClamped >= 80
                                ? "bg-[#166534]"
                                : scoreClamped >= 60
                                ? "bg-[#0F2942]"
                                : "bg-[#B45309]"
                            }`}
                            style={{ width: `${scoreClamped}%` }}
                          />
                        </div>
                      </div>

                      <button
                        type="button"
                        onClick={() => {
                          setGenerateCluster(cluster);
                          setGenerateOpen(true);
                        }}
                        className="inline-flex w-full items-center justify-center gap-1.5 rounded-md bg-[#0F2942] px-3 py-2 text-xs font-semibold text-white transition hover:bg-[#163B5E]"
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        以此熱點生成試卷
                      </button>
                    </div>
                  </div>

                  {/* Expandable Source Attributions */}
                  <div className="mt-4 border-t border-[#F0EDE5] pt-3">
                    <button
                      type="button"
                      onClick={() => toggleExpand(cluster.id)}
                      className="inline-flex items-center gap-1.5 text-xs font-medium text-[#0F2942] hover:underline"
                    >
                      {expanded ? (
                        <ChevronUp className="h-3.5 w-3.5" />
                      ) : (
                        <ChevronDown className="h-3.5 w-3.5" />
                      )}
                      新聞來源出處 ({cluster.source_articles.length} 篇)
                    </button>

                    {expanded && (
                      <div className="mt-2.5 divide-y divide-[#F0EDE5] rounded-md border border-[#E6E3DA] bg-[#FAF9F5]">
                        {cluster.source_articles.length === 0 ? (
                          <p className="px-3.5 py-2.5 text-xs text-[#78808A]">
                            此熱點為主題綜述，暫無獨立新聞條目連結。
                          </p>
                        ) : (
                          cluster.source_articles.map((art) => {
                            const safeHref = safeExternalUrl(art.url);
                            return (
                              <div
                                key={art.id}
                                className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-xs"
                              >
                                <div className="min-w-0 flex-1">
                                  {safeHref ? (
                                    <a
                                      href={safeHref}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="inline-flex items-center gap-1 font-medium text-[#0F2942] hover:underline"
                                    >
                                      <span className="truncate">{art.title}</span>
                                      <ExternalLink className="h-3 w-3 shrink-0 opacity-70" />
                                    </a>
                                  ) : (
                                    <span className="block truncate font-medium text-[#1C232B]">
                                      {art.title}
                                    </span>
                                  )}
                                </div>
                                <div className="flex shrink-0 items-center gap-2 text-[11px] text-[#78808A]">
                                  <span className="rounded bg-white px-1.5 py-0.5 font-medium text-[#525B65] border border-[#E6E3DA]">
                                    {art.source_name}
                                  </span>
                                  <span className="uppercase">{art.language}</span>
                                  <span className="tabular-nums">
                                    {formatDateTimeHK(art.published_at)}
                                  </span>
                                </div>
                              </div>
                            );
                          })
                        )}
                      </div>
                    )}
                  </div>
                </article>
              );
            })
          )}
        </section>
      ) : (
        /* Raw Articles Tab */
        <section className="mt-6 overflow-hidden rounded-lg border border-[#E6E3DA] bg-white">
          {articles.length === 0 ? (
            <div className="p-12 text-center text-xs text-[#525B65]">
              暫無已收錄的新聞條目。
            </div>
          ) : (
            <div className="divide-y divide-[#EDEAE1]">
              {articles.map((art) => {
                const safeHref = safeExternalUrl(art.url);
                return (
                  <div
                    key={art.id}
                    className="flex flex-col justify-between gap-2 p-4 hover:bg-[#FAF9F5]/70 sm:flex-row sm:items-start"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#78808A]">
                        {art.source_name && (
                          <span className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] px-2 py-0.5 font-medium text-[#0F2942]">
                            {art.source_name}
                          </span>
                        )}
                        <span className="font-mono uppercase">{art.language}</span>
                        <span className="tabular-nums">
                          發佈：{formatDateTimeHK(art.published_at || art.fetched_at)}
                        </span>
                      </div>
                      {safeHref ? (
                        <a
                          href={safeHref}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="mt-1.5 inline-flex items-center gap-1.5 font-editorial text-sm font-bold text-[#0F2942] hover:underline"
                        >
                          {art.title}
                          <ExternalLink className="h-3.5 w-3.5 shrink-0 opacity-60" />
                        </a>
                      ) : (
                        <span className="mt-1.5 block font-editorial text-sm font-bold text-[#0F2942]">
                          {art.title}
                        </span>
                      )}
                      {art.summary && (
                        <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-[#525B65]">
                          {art.summary}
                        </p>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      )}

      <GeneratePaperModal
        open={generateOpen}
        onClose={() => {
          setGenerateOpen(false);
          setGenerateCluster(null);
        }}
        initialCluster={generateCluster}
        clusters={clusters}
      />
    </div>
  );
}

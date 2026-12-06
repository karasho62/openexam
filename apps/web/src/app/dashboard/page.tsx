"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Award,
  BarChart3,
  BookOpenCheck,
  CheckCircle2,
  Clock,
  FileCheck2,
  KeyRound,
  LayoutDashboard,
  Loader2,
  RefreshCw,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import {
  formatCountdown,
  formatDateTimeHK,
  getRubricDimensionLabel,
  getTensionMeta,
} from "@/lib/exam-utils";
import type { DashboardStatsResponse } from "@/lib/types";
import { TensionBadge } from "@/components/TensionBadge";

export default function StudyDashboardPage() {
  const { authenticated, user, loading: authLoading, setByokModalOpen } = useAuth();
  const [stats, setStats] = useState<DashboardStatsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadStats = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getDashboardStats();
      setStats(data);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "無法載入備試統計數據，請稍後重試。"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!authLoading && authenticated) {
      void loadStats();
    }
  }, [authLoading, authenticated, loadStats]);

  if (authLoading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
        <div className="flex items-center gap-2 text-sm text-[#525B65]">
          <Loader2 className="h-4 w-4 animate-spin text-[#0F2942]" />
          正在確認登入狀態...
        </div>
      </div>
    );
  }

  if (!authenticated) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
        <div className="rounded-lg border border-[#E6E3DA] bg-white p-8 text-center shadow-[0_1px_3px_rgba(15,41,66,0.04)]">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full border border-[#C5D5E6] bg-[#EAF0F6] text-[#0F2942]">
            <LayoutDashboard className="h-6 w-6" />
          </div>
          <h1 className="mt-4 font-editorial text-2xl font-bold text-[#0F2942]">
            個人 JRE 備試數據面板
          </h1>
          <p className="mx-auto mt-2 max-w-lg text-sm leading-relaxed text-[#525B65]">
            登入或註冊 OpenExam 帳號即可跨裝置保存中英文草稿與批改紀錄、追蹤六維政策嚴謹度進步曲線、自動歸納高頻弱項，並解鎖每日伺服器 AI 批改與出卷配額。
          </p>
          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/login"
              className="rounded-md bg-[#0F2942] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[#163B5E]"
            >
              登入帳號
            </Link>
            <Link
              href="/register"
              className="rounded-md border border-[#D5D0C3] bg-[#FAF9F5] px-5 py-2.5 text-xs font-semibold text-[#0F2942] hover:bg-[#F3F1EA]"
            >
              免費註冊
            </Link>
            <button
              type="button"
              onClick={() => setByokModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#E6E3DA] bg-white px-4 py-2.5 text-xs font-medium text-[#525B65] hover:border-[#0F2942]/40 hover:text-[#0F2942]"
            >
              <KeyRound className="h-3.5 w-3.5" />
              或以訪客 + BYOK 直接練習
            </button>
          </div>
        </div>
      </div>
    );
  }

  const dimensionEntries = Object.entries(stats?.dimension_averages ?? {});

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-sm border border-[#C5D5E6] bg-[#EAF0F6] px-2.5 py-0.5 text-[11px] font-semibold text-[#0F2942]">
            <LayoutDashboard className="h-3.5 w-3.5" />
            PERSONAL STUDY DASHBOARD
          </div>
          <h1 className="mt-2 font-editorial text-2xl font-bold text-[#0F2942]">
            {user?.display_name} 的備試面板
          </h1>
          <p className="mt-1 text-xs text-[#525B65]">
            追蹤作答紀錄、六大評核維度表現與香港政策六大張力盲點
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadStats()}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#D5D0C3] bg-white px-3 py-1.5 text-xs font-medium text-[#0F2942] hover:bg-[#FAF9F5]"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          重新整理
        </button>
      </div>

      {error && (
        <div className="mt-6 flex items-center gap-2 rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-4 text-xs text-[#B91C1C]">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading && !stats ? (
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <div
              key={n}
              className="h-28 animate-pulse rounded-lg border border-[#E6E3DA] bg-white"
            />
          ))}
        </div>
      ) : stats ? (
        <>
          {/* KPI Cards */}
          <section className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg border border-[#E6E3DA] bg-white p-5">
              <div className="flex items-center justify-between text-xs text-[#78808A]">
                <span>累計作答次數</span>
                <BookOpenCheck className="h-4 w-4 text-[#0F2942]" />
              </div>
              <div className="mt-2 font-editorial text-3xl font-bold text-[#0F2942] tabular-nums">
                {stats.total_attempts}
              </div>
              <p className="mt-1 text-[11px] text-[#78808A]">
                涵蓋中文政策與英文個案草稿
              </p>
            </div>

            <div className="rounded-lg border border-[#E6E3DA] bg-white p-5">
              <div className="flex items-center justify-between text-xs text-[#78808A]">
                <span>已完成 AI 批改</span>
                <FileCheck2 className="h-4 w-4 text-[#166534]" />
              </div>
              <div className="mt-2 font-editorial text-3xl font-bold text-[#166534] tabular-nums">
                {stats.graded_attempts}
              </div>
              <p className="mt-1 text-[11px] text-[#78808A]">
                逐段紅筆診斷已歸檔篇數
              </p>
            </div>

            <div className="rounded-lg border border-[#E6E3DA] bg-white p-5">
              <div className="flex items-center justify-between text-xs text-[#78808A]">
                <span>歷史平均得分</span>
                <Award className="h-4 w-4 text-[#B45309]" />
              </div>
              <div className="mt-2 font-editorial text-3xl font-bold text-[#0F2942] tabular-nums">
                {stats.graded_attempts > 0 && stats.average_score !== null
                  ? stats.average_score.toFixed(1)
                  : "—"}
                {stats.graded_attempts > 0 && stats.average_score !== null && (
                  <span className="text-sm font-normal text-[#78808A]">
                    {" "}
                    / 100
                  </span>
                )}
              </div>
              <p className="mt-1 text-[11px] text-[#78808A]">
                75+ 具面試競爭力 (Band A/B)
              </p>
            </div>

            <div className="rounded-lg border border-[#E6E3DA] bg-white p-5">
              <div className="flex items-center justify-between text-xs text-[#78808A]">
                <span>今日伺服器配額</span>
                <CheckCircle2 className="h-4 w-4 text-[#0D9488]" />
              </div>
              <div className="mt-2 space-y-1 text-sm font-semibold text-[#0F2942] tabular-nums">
                <div>
                  AI 批改：{stats.quota.grade_used} /{" "}
                  {user?.role === "admin" ? "∞" : stats.quota.grade_limit}
                </div>
                <div>
                  即場出卷：{stats.quota.gen_used} /{" "}
                  {user?.role === "admin" ? "∞" : stats.quota.gen_limit}
                </div>
              </div>
              <p className="mt-1 text-[11px] text-[#78808A]">
                BYOK 請求不計入伺服器配額
              </p>
            </div>
          </section>

          {/* Dimension Chart + Weak Spots */}
          <section className="mt-6 grid gap-5 lg:grid-cols-12">
            <div className="rounded-lg border border-[#E6E3DA] bg-white p-5 lg:col-span-7">
              <h2 className="flex items-center gap-1.5 font-editorial text-base font-bold text-[#0F2942]">
                <BarChart3 className="h-4 w-4" />
                六維政策嚴謹度平均分（滿分 10）
              </h2>
              {dimensionEntries.length === 0 ? (
                <p className="mt-4 text-xs text-[#78808A]">
                  尚未完成任何 AI 批改，完成首篇批改後將自動顯示六維度雷達統計。
                </p>
              ) : (
                <div className="mt-4 space-y-3.5">
                  {dimensionEntries.map(([dimName, avg]) => {
                    const pct = Math.max(0, Math.min(100, (avg / 10) * 100));
                    return (
                      <div key={dimName}>
                        <div className="flex items-baseline justify-between text-xs">
                          <span className="font-medium text-[#1C232B]">
                            {getRubricDimensionLabel(dimName)}
                          </span>
                          <span className="font-mono font-bold text-[#0F2942] tabular-nums">
                            {avg.toFixed(1)} / 10
                          </span>
                        </div>
                        <div className="mt-1.5 h-2.5 w-full overflow-hidden rounded-full bg-[#EDEAE1]">
                          <div
                            className={`h-full rounded-full ${
                              avg >= 7.5
                                ? "bg-[#166534]"
                                : avg >= 5.5
                                ? "bg-[#0F2942]"
                                : "bg-[#B45309]"
                            }`}
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="rounded-lg border border-[#E6E3DA] bg-white p-5 lg:col-span-5">
              <h2 className="flex items-center gap-1.5 font-editorial text-base font-bold text-[#B45309]">
                <AlertTriangle className="h-4 w-4" />
                重點加強弱項提示
              </h2>
              {stats.weak_spots.length === 0 ? (
                <p className="mt-4 text-xs leading-relaxed text-[#78808A]">
                  目前未偵測到明顯系統性弱項。建議持續輪練六大政策張力與英文多檔案個案題。
                </p>
              ) : (
                <ul className="mt-4 space-y-2.5">
                  {stats.weak_spots.map((spot, idx) => (
                    <li
                      key={`weak-${idx}`}
                      className="rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-3.5 py-2.5 text-xs leading-relaxed text-[#92400E]"
                    >
                      {spot}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>

          {/* 6 Policy Tension Breakdown */}
          <section className="mt-6 overflow-hidden rounded-lg border border-[#E6E3DA] bg-white">
            <div className="border-b border-[#E6E3DA] bg-[#FAF9F5] px-5 py-3.5">
              <h2 className="font-editorial text-base font-bold text-[#0F2942]">
                六大政策張力分類表現
              </h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#E6E3DA] bg-[#F6F4EE] text-[#0F2942]">
                    <th className="px-5 py-2.5 font-semibold">政策張力分類</th>
                    <th className="px-5 py-2.5 font-semibold">核心價值權衡</th>
                    <th className="px-5 py-2.5 text-right font-semibold">
                      練習次數
                    </th>
                    <th className="px-5 py-2.5 text-right font-semibold">
                      平均分數
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EDEAE1]">
                  {stats.tension_breakdown.map((row) => {
                    const meta = getTensionMeta(row.tension);
                    return (
                      <tr key={row.tension} className="hover:bg-[#FAF9F5]/70">
                        <td className="px-5 py-3">
                          <TensionBadge tensionId={row.tension} />
                        </td>
                        <td className="px-5 py-3 text-[#525B65]">
                          {meta.tensionZh}
                        </td>
                        <td className="px-5 py-3 text-right font-mono tabular-nums text-[#0F2942]">
                          {row.count}
                        </td>
                        <td className="px-5 py-3 text-right font-mono font-semibold tabular-nums text-[#0F2942]">
                          {row.avg_score !== null
                            ? `${row.avg_score.toFixed(1)} / 100`
                            : "—"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {/* Recent Attempts Table */}
          <section className="mt-6 overflow-hidden rounded-lg border border-[#E6E3DA] bg-white">
            <div className="flex items-center justify-between border-b border-[#E6E3DA] bg-[#FAF9F5] px-5 py-3.5">
              <h2 className="font-editorial text-base font-bold text-[#0F2942]">
                最近作答與批改紀錄
              </h2>
              <Link
                href="/"
                className="text-xs font-medium text-[#0F2942] hover:underline"
              >
                前往每日試卷庫 →
              </Link>
            </div>
            {stats.recent_attempts.length === 0 ? (
              <div className="p-8 text-center text-xs text-[#78808A]">
                尚無作答紀錄，立即挑選一份模擬卷開始三小時實戰練習。
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E6E3DA] bg-[#F6F4EE] text-[#0F2942]">
                      <th className="px-5 py-2.5 font-semibold">試卷</th>
                      <th className="px-4 py-2.5 font-semibold">卷別</th>
                      <th className="px-4 py-2.5 text-right font-semibold">
                        字數
                      </th>
                      <th className="px-4 py-2.5 text-right font-semibold">
                        用時
                      </th>
                      <th className="px-4 py-2.5 font-semibold">狀態</th>
                      <th className="px-4 py-2.5 text-right font-semibold">
                        得分
                      </th>
                      <th className="px-4 py-2.5 font-semibold">更新時間</th>
                      <th className="px-5 py-2.5 text-right font-semibold">
                        操作
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EDEAE1]">
                    {stats.recent_attempts.map((att) => (
                      <tr key={att.id} className="hover:bg-[#FAF9F5]/70">
                        <td className="px-5 py-3">
                          <div className="font-semibold text-[#0F2942]">
                            {att.paper_code || `Paper #${att.paper_id}`}
                          </div>
                          {att.paper_title_zh && (
                            <div className="max-w-xs truncate text-[11px] text-[#525B65]">
                              {att.paper_title_zh}
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <span className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#0F2942]">
                            {att.question_key === "cn" ? "Q1 中文" : "Q2 EN"}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right font-mono tabular-nums">
                          {att.word_count}
                        </td>
                        <td className="px-4 py-3 text-right font-mono tabular-nums text-[#525B65]">
                          <span className="inline-flex items-center gap-1">
                            <Clock className="h-3 w-3" />
                            {formatCountdown(att.elapsed_seconds)}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`rounded-sm border px-2 py-0.5 text-[11px] font-medium ${
                              att.status === "graded"
                                ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#166534]"
                                : "border-[#E6E3DA] bg-[#FAF9F5] text-[#525B65]"
                            }`}
                          >
                            {att.status === "graded" ? "已批改" : "草稿"}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right font-mono font-bold tabular-nums text-[#0F2942]">
                          {att.overall_score !== null
                            ? `${Math.round(att.overall_score)}`
                            : "—"}
                        </td>
                        <td className="px-4 py-3 text-[#78808A] tabular-nums">
                          {formatDateTimeHK(att.updated_at)}
                        </td>
                        <td className="px-5 py-3 text-right">
                          <Link
                            href={`/papers/${att.paper_id}`}
                            className="inline-flex items-center gap-1 font-semibold text-[#0F2942] hover:underline"
                          >
                            進入考場
                            <ArrowRight className="h-3 w-3" />
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      ) : null}
    </div>
  );
}

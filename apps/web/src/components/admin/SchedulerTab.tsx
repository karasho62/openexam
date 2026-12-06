"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  CalendarClock,
  CheckCircle2,
  Loader2,
  Play,
  RefreshCw,
  Save,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { formatDateTimeHK } from "@/lib/exam-utils";
import type {
  DailyPipelineRunResponse,
  DifficultyMode,
  PipelineJobOut,
  SchedulerSettingsOut,
} from "@/lib/types";

export function SchedulerTab() {
  const [settings, setSettings] = useState<SchedulerSettingsOut>({
    pack_id: "hk-jre",
    enabled: true,
    cron_expr: "0 7 * * *",
    timezone: "Asia/Hong_Kong",
    daily_paper_count: 2,
    default_mode: "realistic",
  });
  const [jobs, setJobs] = useState<PipelineJobOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);

  // Manual trigger options
  const [runCount, setRunCount] = useState(1);
  const [runMode, setRunMode] = useState<DifficultyMode>("realistic");
  const [runCrawl, setRunCrawl] = useState(false);
  const [runningPipeline, setRunningPipeline] = useState(false);
  const [runResult, setRunResult] = useState<DailyPipelineRunResponse | null>(
    null
  );
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sched, jobRes] = await Promise.all([
        api.adminGetScheduler("hk-jre"),
        api.adminListJobs(30),
      ]);
      setSettings(sched);
      setRunMode(sched.default_mode);
      setJobs(jobRes.items);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "載入排程設定與任務歷史失敗。"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSaveMsg(null);
    try {
      const updated = await api.adminUpdateScheduler({
        pack_id: settings.pack_id || "hk-jre",
        enabled: settings.enabled,
        cron_expr: settings.cron_expr.trim(),
        timezone: settings.timezone.trim(),
        daily_paper_count: Math.max(1, Number(settings.daily_paper_count) || 1),
        default_mode: settings.default_mode,
      });
      setSettings(updated);
      setSaveMsg("每日自動出卷排程已更新並即時生效。");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "儲存排程設定失敗。");
    } finally {
      setSaving(false);
    }
  };

  const handleTriggerDaily = async () => {
    setRunningPipeline(true);
    setError(null);
    setRunResult(null);
    try {
      const res = await api.adminRunDailyPipeline({
        pack_id: "hk-jre",
        paper_count: Math.max(1, runCount),
        difficulty_mode: runMode,
        run_crawl: runCrawl,
      });
      setRunResult(res);
      const jobRes = await api.adminListJobs(30);
      setJobs(jobRes.items);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "觸發每日批量出卷失敗。"
      );
    } finally {
      setRunningPipeline(false);
    }
  };

  return (
    <div className="space-y-5">
      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-xs text-[#B91C1C]">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {saveMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-[#A7F3D0] bg-[#ECFDF5] px-4 py-3 text-xs text-[#166534]">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{saveMsg}</span>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Scheduler Settings Form */}
        <form
          onSubmit={handleSave}
          className="rounded-lg border border-[#E6E3DA] bg-white p-5 space-y-4 lg:col-span-7"
        >
          <div className="flex items-center justify-between border-b border-[#F0EDE5] pb-3">
            <div>
              <h2 className="flex items-center gap-1.5 font-editorial text-base font-bold text-[#0F2942]">
                <CalendarClock className="h-4 w-4" />
                每日自動出卷排程設定 (hk-jre)
              </h2>
              <p className="text-xs text-[#525B65]">
                由 APScheduler 每日定時抓取新聞、聚類熱點並生成經數值校驗之雙語模擬卷
              </p>
            </div>
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-[#0F2942]">
              <input
                type="checkbox"
                checked={settings.enabled}
                onChange={(e) =>
                  setSettings((s) => ({ ...s, enabled: e.target.checked }))
                }
                className="h-4 w-4 accent-[#0F2942]"
              />
              啟用排程
            </label>
          </div>

          <div className="grid gap-3.5 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#0F2942]">
                Cron 表達式
              </label>
              <input
                type="text"
                required
                value={settings.cron_expr}
                onChange={(e) =>
                  setSettings((s) => ({ ...s, cron_expr: e.target.value }))
                }
                placeholder="0 7 * * *"
                className="w-full rounded-md border border-[#D5D0C3] px-3 py-2 font-mono text-xs focus:border-[#0F2942] focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-[#0F2942]">
                時區 (Timezone)
              </label>
              <input
                type="text"
                required
                value={settings.timezone}
                onChange={(e) =>
                  setSettings((s) => ({ ...s, timezone: e.target.value }))
                }
                className="w-full rounded-md border border-[#D5D0C3] px-3 py-2 font-mono text-xs focus:border-[#0F2942] focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-[#0F2942]">
                每日出卷數量（至少 1 份）
              </label>
              <input
                type="number"
                min={1}
                max={10}
                required
                value={settings.daily_paper_count}
                onChange={(e) =>
                  setSettings((s) => ({
                    ...s,
                    daily_paper_count: Math.max(1, Number(e.target.value) || 1),
                  }))
                }
                className="w-full rounded-md border border-[#D5D0C3] px-3 py-2 font-mono text-xs tabular-nums focus:border-[#0F2942] focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-[#0F2942]">
                預設難度模式
              </label>
              <select
                value={settings.default_mode}
                onChange={(e) =>
                  setSettings((s) => ({
                    ...s,
                    default_mode: e.target.value as DifficultyMode,
                  }))
                }
                className="w-full rounded-md border border-[#D5D0C3] bg-white px-3 py-2 text-xs focus:border-[#0F2942] focus:outline-none"
              >
                <option value="realistic">實戰模式 (Realistic)</option>
                <option value="foundation">基礎框架 (Foundation)</option>
              </select>
            </div>
          </div>

          <div className="flex justify-end border-t border-[#F0EDE5] pt-3">
            <button
              type="submit"
              disabled={saving || loading}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163B5E] disabled:opacity-50"
            >
              {saving ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Save className="h-3.5 w-3.5" />
              )}
              儲存排程設定
            </button>
          </div>
        </form>

        {/* Manual Trigger Card */}
        <div className="flex flex-col justify-between rounded-lg border border-[#E6E3DA] bg-[#FAF9F5] p-5 lg:col-span-5">
          <div>
            <h2 className="font-editorial text-base font-bold text-[#0F2942]">
              立即觸發每日批量出卷
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-[#525B65]">
              手動執行完整出卷流水線（可選先重新抓取最新香港新聞），立即發佈通過數值校驗的雙語模擬試卷。
            </p>

            <div className="mt-4 grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-[11px] font-semibold text-[#0F2942]">
                  本次生成份數
                </label>
                <input
                  type="number"
                  min={1}
                  max={5}
                  value={runCount}
                  onChange={(e) =>
                    setRunCount(Math.max(1, Number(e.target.value) || 1))
                  }
                  className="w-full rounded-md border border-[#D5D0C3] bg-white px-3 py-1.5 font-mono text-xs tabular-nums"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-semibold text-[#0F2942]">
                  難度模式
                </label>
                <select
                  value={runMode}
                  onChange={(e) => setRunMode(e.target.value as DifficultyMode)}
                  className="w-full rounded-md border border-[#D5D0C3] bg-white px-2.5 py-1.5 text-xs"
                >
                  <option value="realistic">Realistic</option>
                  <option value="foundation">Foundation</option>
                </select>
              </div>
            </div>

            <label className="mt-3 inline-flex cursor-pointer items-center gap-2 text-xs text-[#1C232B]">
              <input
                type="checkbox"
                checked={runCrawl}
                onChange={(e) => setRunCrawl(e.target.checked)}
                className="h-4 w-4 accent-[#0F2942]"
              />
              出卷前先執行即時 RSS 抓取與聚類
            </label>
          </div>

          <div className="mt-4 space-y-3">
            <button
              type="button"
              disabled={runningPipeline}
              onClick={() => void handleTriggerDaily()}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-md bg-[#166534] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#14532D] disabled:opacity-50"
            >
              {runningPipeline ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5" />
              )}
              {runningPipeline ? "流水線執行中..." : "立即觸發每日批量出卷"}
            </button>

            {runResult && (
              <div className="rounded-md border border-[#A7F3D0] bg-white p-3 text-xs">
                <div className="font-semibold text-[#166534]">
                  ✓ 已完成批量出卷 ({runResult.generated_papers.length} 份)
                </div>
                <ul className="mt-1.5 space-y-1">
                  {runResult.generated_papers.map((p) => (
                    <li key={p.id}>
                      <Link
                        href={`/papers/${p.id}`}
                        className="font-medium text-[#0F2942] underline"
                      >
                        {p.paper_code} · {p.title_zh}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Pipeline Job History */}
      <div className="overflow-hidden rounded-lg border border-[#E6E3DA] bg-white">
        <div className="flex items-center justify-between border-b border-[#E6E3DA] bg-[#FAF9F5] px-4 py-3">
          <h3 className="font-editorial text-sm font-bold text-[#0F2942]">
            任務執行歷史 (pipeline_jobs)
          </h3>
          <button
            type="button"
            onClick={() => void loadData()}
            className="inline-flex items-center gap-1 text-xs text-[#0F2942] hover:underline"
          >
            <RefreshCw className={`h-3 w-3 ${loading ? "animate-spin" : ""}`} />
            刷新
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#E6E3DA] bg-[#F6F4EE] text-[#0F2942]">
                <th className="px-4 py-2.5 font-semibold">ID</th>
                <th className="px-4 py-2.5 font-semibold">任務類型</th>
                <th className="px-4 py-2.5 font-semibold">狀態</th>
                <th className="px-4 py-2.5 font-semibold">產出試卷</th>
                <th className="px-4 py-2.5 font-semibold">開始 / 完成時間</th>
                <th className="px-4 py-2.5 font-semibold">錯誤訊息</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDEAE1]">
              {jobs.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-[#78808A]">
                    尚無流水線任務紀錄。
                  </td>
                </tr>
              ) : (
                jobs.map((job) => {
                  const paperIds =
                    job.result_paper_ids ?? job.result_paper_ids_json ?? [];
                  return (
                    <tr key={job.id} className="hover:bg-[#FAF9F5]/70">
                      <td className="px-4 py-2.5 font-mono tabular-nums text-[#0F2942]">
                        #{job.id}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[#1C232B]">
                        {job.job_type}
                      </td>
                      <td className="px-4 py-2.5">
                        <span
                          className={`rounded-sm border px-2 py-0.5 text-[11px] font-medium ${
                            job.status === "succeeded" || job.status === "completed"
                              ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#166534]"
                              : job.status === "failed"
                              ? "border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]"
                              : "border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]"
                          }`}
                        >
                          {job.status}
                        </span>
                      </td>
                      <td className="px-4 py-2.5">
                        {paperIds.length > 0 ? (
                          <div className="flex flex-wrap gap-1.5">
                            {paperIds.map((pid) => (
                              <Link
                                key={pid}
                                href={`/papers/${pid}`}
                                className="rounded bg-[#EAF0F6] px-1.5 py-0.5 font-mono text-[11px] text-[#0F2942] hover:underline"
                              >
                                #{pid}
                              </Link>
                            ))}
                          </div>
                        ) : (
                          <span className="text-[#78808A]">—</span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-[11px] text-[#525B65] tabular-nums">
                        <div>起：{formatDateTimeHK(job.started_at)}</div>
                        <div>終：{formatDateTimeHK(job.finished_at)}</div>
                      </td>
                      <td className="px-4 py-2.5 max-w-xs truncate text-[11px] text-[#B91C1C]">
                        {job.error_message || "—"}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

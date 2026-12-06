"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  FilePlus2,
  KeyRound,
  Loader2,
  Sparkles,
  X,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { DifficultyMode, PolicyClusterOut } from "@/lib/types";

interface GeneratePaperModalProps {
  open: boolean;
  onClose: () => void;
  initialCluster?: PolicyClusterOut | null;
  clusters?: PolicyClusterOut[];
  onGenerated?: (paperId: number) => void;
}

export function GeneratePaperModal({
  open,
  onClose,
  initialCluster = null,
  clusters = [],
  onGenerated,
}: GeneratePaperModalProps) {
  const router = useRouter();
  const { authenticated, user, quota, isByokActive, setByokModalOpen, refreshAuth } =
    useAuth();

  const [mode, setMode] = useState<DifficultyMode>("realistic");
  const [sourceMode, setSourceMode] = useState<"cluster" | "custom">("cluster");
  const [selectedClusterId, setSelectedClusterId] = useState<string>("");
  const [customTopic, setCustomTopic] = useState("");
  const [customContext, setCustomContext] = useState("");
  const [availableClusters, setAvailableClusters] = useState<PolicyClusterOut[]>(clusters);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    if (initialCluster) {
      setSourceMode("cluster");
      setSelectedClusterId(String(initialCluster.id));
    } else {
      setSelectedClusterId("");
    }
    if (clusters.length > 0) {
      setAvailableClusters(clusters);
    } else {
      void api
        .getRadarClusters({ pack_id: "hk-jre", limit: 20 })
        .then((res) => setAvailableClusters(res.items))
        .catch(() => {
          // Optional enhancement
        });
    }
  }, [open, initialCluster, clusters]);

  if (!open) return null;

  const isAdmin = user?.role === "admin";
  const hasServerQuota =
    authenticated &&
    (isAdmin || (quota ? quota.gen_used < quota.gen_limit : true));
  const canGenerate = isByokActive || hasServerQuota;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!canGenerate) {
      setError("請先登入帳號使用每日生成配額，或點擊下方啟用臨時 BYOK 金鑰。");
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        pack_id: "hk-jre",
        difficulty_mode: mode,
        ...(sourceMode === "cluster" && selectedClusterId
          ? { cluster_id: Number(selectedClusterId) }
          : {}),
        ...(sourceMode === "custom" && customTopic.trim()
          ? {
              custom_topic: customTopic.trim(),
              custom_context: customContext.trim() || undefined,
            }
          : {}),
      };
      const res = await api.generatePaper(payload);
      void refreshAuth();
      onClose();
      if (onGenerated) {
        onGenerated(res.paper.id);
      } else {
        router.push(`/papers/${res.paper.id}`);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError("試卷生成失敗，請稍後再試。");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F2942]/45 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="generate-paper-title"
    >
      <div className="w-full max-w-xl rounded-lg border border-[#E6E3DA] bg-white shadow-xl">
        <div className="flex items-start justify-between border-b border-[#E6E3DA] bg-[#FAF9F5] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-md bg-[#0F2942] text-white">
              <FilePlus2 className="h-4 w-4" />
            </div>
            <div>
              <h2
                id="generate-paper-title"
                className="font-editorial text-base font-bold text-[#0F2942]"
              >
                即時生成雙語 JRE 模擬試卷
              </h2>
              <p className="text-xs text-[#525B65]">
                自動建構中文政策題 + 英文多檔案個案題，並經確定性數學閘門校驗
              </p>
            </div>
          </div>
          <button
            type="button"
            disabled={submitting}
            onClick={onClose}
            className="rounded p-1 text-[#525B65] hover:bg-[#EDEAE1] hover:text-[#0F2942]"
            aria-label="關閉視窗"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 px-5 py-4">
          {/* Authorization Status Banner */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#E6E3DA] bg-[#FAF9F5] px-3.5 py-2.5 text-xs">
            {isByokActive ? (
              <span className="font-medium text-[#166534]">
                ✓ 使用自帶 BYOK 金鑰（不消耗伺服器配額）
              </span>
            ) : isAdmin ? (
              <span className="font-medium text-[#0F2942]">
                ✓ 管理員權限（無配額上限）
              </span>
            ) : authenticated && quota ? (
              <span className="text-[#1C232B] tabular-nums">
                今日伺服器生成配額：{" "}
                <strong className="text-[#0F2942]">
                  {quota.gen_used} / {quota.gen_limit}
                </strong>
              </span>
            ) : (
              <span className="text-[#B45309]">
                訪客身份需登入或啟用 BYOK 金鑰方可觸發即場出卷
              </span>
            )}
            {!isByokActive && (
              <div className="flex items-center gap-2">
                {!authenticated && (
                  <Link
                    href="/login"
                    onClick={onClose}
                    className="font-medium text-[#0F2942] underline underline-offset-2"
                  >
                    前往登入
                  </Link>
                )}
                <button
                  type="button"
                  onClick={() => setByokModalOpen(true)}
                  className="inline-flex items-center gap-1 rounded border border-[#D5D0C3] bg-white px-2 py-0.5 text-[11px] font-medium text-[#0F2942] hover:bg-[#F3F1EA]"
                >
                  <KeyRound className="h-3 w-3" />
                  設定 BYOK
                </button>
              </div>
            )}
          </div>

          {/* Difficulty Mode */}
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-[#0F2942]">
              試卷難度模式
            </label>
            <div className="grid grid-cols-2 gap-2.5">
              <button
                type="button"
                onClick={() => setMode("realistic")}
                className={`rounded-md border p-3 text-left transition ${
                  mode === "realistic"
                    ? "border-[#0F2942] bg-[#EAF0F6]/60 ring-1 ring-[#0F2942]"
                    : "border-[#E6E3DA] bg-white hover:bg-[#FAF9F5]"
                }`}
              >
                <div className="text-xs font-bold text-[#0F2942]">
                  實戰模式 (Realistic)
                </div>
                <p className="mt-1 text-[11px] leading-relaxed text-[#525B65]">
                  貼近近年真題，含多份英文 Data Files 與分母／時點／法定權限陷阱。
                </p>
              </button>
              <button
                type="button"
                onClick={() => setMode("foundation")}
                className={`rounded-md border p-3 text-left transition ${
                  mode === "foundation"
                    ? "border-[#0F2942] bg-[#EAF0F6]/60 ring-1 ring-[#0F2942]"
                    : "border-[#E6E3DA] bg-white hover:bg-[#FAF9F5]"
                }`}
              >
                <div className="text-xs font-bold text-[#0F2942]">
                  基礎框架 (Foundation)
                </div>
                <p className="mt-1 text-[11px] leading-relaxed text-[#525B65]">
                  附 5 層政策論述大綱、四維利弊分析表與 EO 常用承轉語提示。
                </p>
              </button>
            </div>
          </div>

          {/* Topic Source */}
          <div>
            <div className="mb-2 flex items-center gap-4 border-b border-[#E6E3DA]">
              <button
                type="button"
                onClick={() => setSourceMode("cluster")}
                className={`pb-2 text-xs font-semibold transition ${
                  sourceMode === "cluster"
                    ? "border-b-2 border-[#0F2942] text-[#0F2942]"
                    : "text-[#78808A] hover:text-[#1C232B]"
                }`}
              >
                從香港政策雷達選題
              </button>
              <button
                type="button"
                onClick={() => setSourceMode("custom")}
                className={`pb-2 text-xs font-semibold transition ${
                  sourceMode === "custom"
                    ? "border-b-2 border-[#0F2942] text-[#0F2942]"
                    : "text-[#78808A] hover:text-[#1C232B]"
                }`}
              >
                自訂香港政策議題
              </button>
            </div>

            {sourceMode === "cluster" ? (
              <div>
                <label className="mb-1 block text-xs text-[#525B65]">
                  選擇已聚類的香港時事熱點（留空則由系統自動挑選最高分熱點）
                </label>
                <select
                  value={selectedClusterId}
                  onChange={(e) => setSelectedClusterId(e.target.value)}
                  className="w-full rounded-md border border-[#D5D0C3] bg-white px-3 py-2 text-sm text-[#1C232B] focus:border-[#0F2942] focus:outline-none"
                >
                  <option value="">自動選取最新高分政策熱點</option>
                  {initialCluster &&
                    !availableClusters.some((c) => c.id === initialCluster.id) && (
                      <option value={String(initialCluster.id)}>
                        [{initialCluster.cluster_date}] {initialCluster.title_zh} (分數 {initialCluster.score})
                      </option>
                    )}
                  {availableClusters.map((c) => (
                    <option key={c.id} value={String(c.id)}>
                      [{c.cluster_date}] {c.title_zh} ({c.score}分)
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <div className="space-y-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#0F2942]">
                    政策議題標題
                  </label>
                  <input
                    type="text"
                    value={customTopic}
                    onChange={(e) => setCustomTopic(e.target.value)}
                    placeholder="例如：網約車發牌規管與的士牌照過渡安排"
                    className="w-full rounded-md border border-[#D5D0C3] px-3 py-2 text-sm focus:border-[#0F2942] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#0F2942]">
                    背景要點／爭議焦點（選填）
                  </label>
                  <textarea
                    rows={3}
                    value={customContext}
                    onChange={(e) => setCustomContext(e.target.value)}
                    placeholder="可補充政策時間點、持份者爭議、財政或法定權限限制..."
                    className="w-full rounded-md border border-[#D5D0C3] px-3 py-2 text-sm focus:border-[#0F2942] focus:outline-none"
                  />
                </div>
              </div>
            )}
          </div>

          {error && (
            <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-xs text-[#B91C1C]">
              {error}
            </div>
          )}

          {submitting && (
            <div className="flex items-center gap-2.5 rounded-md border border-[#C5D5E6] bg-[#EAF0F6]/70 px-3.5 py-2.5 text-xs text-[#0F2942]">
              <Loader2 className="h-4 w-4 animate-spin shrink-0" />
              <span>
                正在編製雙語試題、執行 AST 數值校驗與生成雙立場參考答案，請稍候…
              </span>
            </div>
          )}

          <div className="flex items-center justify-end gap-2 border-t border-[#E6E3DA] pt-4">
            <button
              type="button"
              disabled={submitting}
              onClick={onClose}
              className="rounded-md border border-[#D5D0C3] bg-white px-3.5 py-2 text-xs font-medium text-[#525B65] hover:bg-[#FAF9F5]"
            >
              取消
            </button>
            <button
              type="submit"
              disabled={submitting || !canGenerate}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-4 py-2 text-xs font-medium text-white hover:bg-[#163B5E] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )}
              {submitting ? "正在生成與校驗..." : "開始生成模擬卷"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

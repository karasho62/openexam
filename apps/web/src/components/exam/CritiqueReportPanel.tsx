"use client";

import React from "react";
import {
  CheckCircle2,
  ClipboardCheck,
  Compass,
  PenLine,
  ShieldAlert,
  Sparkles,
  XCircle,
} from "lucide-react";
import {
  getBandStyle,
  getRatingStyle,
  getTrapStatusMeta,
} from "@/lib/exam-utils";
import type { JREGradingReport } from "@/lib/types";

interface CritiqueReportPanelProps {
  report: JREGradingReport;
  persisted: boolean;
}

export function CritiqueReportPanel({
  report,
  persisted,
}: CritiqueReportPanelProps) {
  const bandClass = getBandStyle(report.band);

  return (
    <div className="space-y-5">
      {/* Score & Band Header */}
      <section className="rounded-lg border border-[#E6E3DA] bg-[#FAF9F5] p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`rounded-sm border px-2.5 py-0.5 text-xs font-bold ${bandClass}`}
              >
                {report.band}
              </span>
              <span className="rounded-sm border border-[#D5D0C3] bg-white px-2 py-0.5 text-[11px] text-[#525B65]">
                {persisted ? "已儲存至備試紀錄" : "即時訪客批改（未入庫）"}
              </span>
            </div>
            <div className="mt-2.5 text-xs text-[#525B65]">
              偵測立場：
              <strong className="text-[#0F2942]">{report.detected_stance}</strong>
            </div>
          </div>

          <div className="text-right">
            <div className="text-[11px] font-medium uppercase tracking-wider text-[#78808A]">
              綜合評分
            </div>
            <div className="font-editorial text-3xl font-bold text-[#0F2942] tabular-nums">
              {Math.round(report.overall_score)}
              <span className="text-sm font-normal text-[#78808A]"> / 100</span>
            </div>
          </div>
        </div>

        <p className="mt-3 border-t border-[#E6E3DA] pt-3 text-xs leading-relaxed text-[#1C232B]">
          {report.executive_summary}
        </p>
      </section>

      {/* 6-Dimension Policy Rigor Score Bars */}
      <section className="rounded-lg border border-[#E6E3DA] bg-white p-4">
        <h3 className="flex items-center gap-1.5 font-editorial text-sm font-bold text-[#0F2942]">
          <Compass className="h-4 w-4 text-[#0F2942]" />
          六維政策嚴謹度評分（每項滿分 10 分）
        </h3>
        <div className="mt-3 space-y-3">
          {report.rubric_dimensions.map((dim) => {
            const pct = Math.max(0, Math.min(100, (dim.score / 10) * 100));
            const barColor =
              dim.score >= 7.5
                ? "bg-[#166534]"
                : dim.score >= 5.5
                ? "bg-[#0F2942]"
                : dim.score >= 4
                ? "bg-[#B45309]"
                : "bg-[#B91C1C]";
            return (
              <div key={dim.dimension_id}>
                <div className="flex items-baseline justify-between gap-2 text-xs">
                  <span className="font-semibold text-[#1C232B]">
                    {dim.name}
                  </span>
                  <span className="font-mono font-bold text-[#0F2942] tabular-nums">
                    {dim.score.toFixed(1)} / 10
                  </span>
                </div>
                <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-[#EDEAE1]">
                  <div
                    className={`h-full rounded-full ${barColor}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <p className="mt-1 text-[11px] leading-relaxed text-[#525B65]">
                  {dim.comment}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* 4 EO Civil-Service Writing Guardrails */}
      {report.eo_guardrails.length > 0 && (
        <section className="rounded-lg border border-[#E6E3DA] bg-white p-4">
          <h3 className="flex items-center gap-1.5 font-editorial text-sm font-bold text-[#0F2942]">
            <ClipboardCheck className="h-4 w-4 text-[#0D9488]" />
            EO 公文寫作護欄檢核
          </h3>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {report.eo_guardrails.map((check, i) => (
              <div
                key={`eo-${i}`}
                className={`flex items-start gap-2 rounded-md border p-2.5 text-xs ${
                  check.passed
                    ? "border-[#A7F3D0] bg-[#ECFDF5]/60"
                    : "border-[#FDE68A] bg-[#FFFBEB]"
                }`}
              >
                {check.passed ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#166534]" />
                ) : (
                  <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#B45309]" />
                )}
                <div>
                  <div className="font-semibold text-[#0F2942]">
                    {check.check_name}
                  </div>
                  <p className="mt-0.5 text-[11px] leading-relaxed text-[#525B65]">
                    {check.note}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Trap Hit Checklist */}
      {report.trap_results.length > 0 && (
        <section className="rounded-lg border border-[#E6E3DA] bg-white p-4">
          <h3 className="flex items-center gap-1.5 font-editorial text-sm font-bold text-[#0F2942]">
            <ShieldAlert className="h-4 w-4 text-[#B91C1C]" />
            預設陷阱識別清單
          </h3>
          <div className="mt-3 space-y-2.5">
            {report.trap_results.map((trap) => {
              const statusMeta = getTrapStatusMeta(trap.status);
              return (
                <div
                  key={trap.trap_id}
                  className="rounded-md border border-[#EDEAE1] bg-[#FAF9F5] p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[#0F2942]">
                      {trap.title}
                    </span>
                    <span
                      className={`rounded-sm border px-2 py-0.5 text-[11px] font-semibold ${statusMeta.badgeClass}`}
                    >
                      {statusMeta.labelZh}
                    </span>
                  </div>
                  <p className="mt-1.5 text-[11px] leading-relaxed text-[#525B65]">
                    {trap.evidence}
                  </p>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* Paragraph-by-Paragraph Red-Pen Cards */}
      <section className="space-y-3">
        <h3 className="flex items-center gap-1.5 font-editorial text-sm font-bold text-[#0F2942]">
          <PenLine className="h-4 w-4 text-[#B91C1C]" />
          逐段紅筆診斷與改寫建議 ({report.paragraph_critiques.length} 段)
        </h3>
        {report.paragraph_critiques.map((item) => {
          const style = getRatingStyle(item.rating);
          return (
            <article
              key={`crit-${item.paragraph_index}`}
              className={`rounded-md border border-[#E6E3DA] border-l-4 ${style.borderClass} bg-white p-4 shadow-[0_1px_2px_rgba(15,41,66,0.03)]`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono text-xs font-bold text-[#0F2942] tabular-nums">
                  第 {item.paragraph_index + 1} 段
                </span>
                <span
                  className={`rounded-sm border px-2 py-0.5 text-[11px] font-semibold ${style.badgeClass}`}
                >
                  {style.labelZh}
                </span>
              </div>

              <blockquote className="mt-2 rounded bg-[#FAF9F5] px-3 py-2 text-xs italic leading-relaxed text-[#525B65]">
                「{item.excerpt}」
              </blockquote>

              <div className="mt-3 text-xs leading-relaxed text-[#1C232B]">
                <span className="font-semibold text-[#0F2942]">診斷：</span>
                {item.diagnosis}
              </div>

              {item.rewrite_suggestion && (
                <div className="mt-2.5 rounded-md border border-[#C5D5E6] bg-[#EAF0F6]/55 px-3 py-2.5 text-xs leading-relaxed text-[#0F2942]">
                  <div className="font-semibold">建議改寫方向：</div>
                  <p className="mt-0.5 text-[#1C232B]">
                    {item.rewrite_suggestion}
                  </p>
                </div>
              )}
            </article>
          );
        })}
      </section>

      {/* Next Practice Actions */}
      {report.next_practice_actions.length > 0 && (
        <section className="rounded-lg border border-[#BBF7D0] bg-[#ECFDF5]/60 p-4">
          <h3 className="flex items-center gap-1.5 font-editorial text-sm font-bold text-[#166534]">
            <Sparkles className="h-4 w-4" />
            下一次練習行動建議
          </h3>
          <ol className="mt-2.5 list-decimal space-y-1.5 pl-4 text-xs leading-relaxed text-[#1C232B]">
            {report.next_practice_actions.map((action, idx) => (
              <li key={`next-${idx}`}>{action}</li>
            ))}
          </ol>
        </section>
      )}
    </div>
  );
}

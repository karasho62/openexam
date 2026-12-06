"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, ShieldCheck, X, XCircle } from "lucide-react";
import type { VerificationReport } from "@/lib/types";

interface VerificationModalProps {
  open: boolean;
  onClose: () => void;
  paperCode: string;
  report: VerificationReport;
}

export function VerificationModal({
  open,
  onClose,
  paperCode,
  report,
}: VerificationModalProps) {
  if (!open) return null;

  const passedCount = report.checks.filter((c) => c.passed).length;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F2942]/45 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="verify-modal-title"
    >
      <div className="flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden rounded-lg border border-[#E6E3DA] bg-white shadow-xl">
        <div className="flex items-start justify-between border-b border-[#E6E3DA] bg-[#FAF9F5] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div
              className={`flex h-9 w-9 items-center justify-center rounded-md ${
                report.passed
                  ? "bg-[#166534] text-white"
                  : "bg-[#B45309] text-white"
              }`}
            >
              <ShieldCheck className="h-4 w-4" />
            </div>
            <div>
              <h2
                id="verify-modal-title"
                className="font-editorial text-base font-bold text-[#0F2942]"
              >
                確定性數值與合規校驗報告 · {paperCode}
              </h2>
              <p className="text-xs text-[#525B65] tabular-nums">
                通過 {passedCount} / {report.checks.length} 項安全 AST 算術與結構檢查
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-[#525B65] hover:bg-[#EDEAE1] hover:text-[#0F2942]"
            aria-label="關閉校驗報告"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="archival-scroll flex-1 space-y-4 overflow-y-auto px-5 py-4">
          {report.errors.length > 0 && (
            <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#B91C1C]">
              <p className="font-semibold">錯誤摘要</p>
              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                {report.errors.map((err, i) => (
                  <li key={`verr-${i}`}>{err}</li>
                ))}
              </ul>
            </div>
          )}

          {report.warnings.length > 0 && (
            <div className="rounded-md border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs text-[#B45309]">
              <p className="flex items-center gap-1 font-semibold">
                <AlertTriangle className="h-3.5 w-3.5" />
                注意事項
              </p>
              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                {report.warnings.map((w, i) => (
                  <li key={`vwarn-${i}`}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="divide-y divide-[#EDEAE1] rounded-md border border-[#E6E3DA]">
            {report.checks.map((check) => (
              <div
                key={check.check_id}
                className="flex items-start gap-3 px-3.5 py-2.5 text-xs"
              >
                {check.passed ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#166534]" />
                ) : (
                  <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#B91C1C]" />
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] px-1.5 py-0.5 font-mono text-[10px] uppercase text-[#525B65]">
                      {check.category}
                    </span>
                    <span className="font-mono text-[11px] text-[#78808A]">
                      {check.check_id}
                    </span>
                  </div>
                  <p className="mt-1 text-[#1C232B]">{check.message}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

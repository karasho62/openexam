"use client";

import React from "react";
import {
  AlertTriangle,
  BookOpen,
  Eye,
  EyeOff,
  Scale,
  ShieldAlert,
} from "lucide-react";
import { getTrapTypeLabel } from "@/lib/exam-utils";
import type { PlantedTrap, QuestionAnswerKey } from "@/lib/types";

interface AnswerKeyPanelProps {
  answerKey: QuestionAnswerKey;
  plantedTraps: PlantedTrap[];
  revealed: boolean;
  onToggleReveal: () => void;
}

export function AnswerKeyPanel({
  answerKey,
  plantedTraps,
  revealed,
  onToggleReveal,
}: AnswerKeyPanelProps) {
  if (!revealed) {
    return (
      <div className="rounded-md border border-[#E6E3DA] bg-white p-6 text-center">
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full border border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]">
          <EyeOff className="h-5 w-5" />
        </div>
        <h3 className="mt-3 font-editorial text-base font-bold text-[#0F2942]">
          參考答案與預設陷阱解析（防劇透保護）
        </h3>
        <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-[#525B65]">
          為保留真實三小時 JRE 審題與拆解數據陷阱的訓練效果，範文、反方立場大綱及陷阱解析預設隱藏。建議完成起草或 AI 批改後再展開對照。
        </p>
        <button
          type="button"
          onClick={onToggleReveal}
          className="mt-4 inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163B5E]"
        >
          <Eye className="h-3.5 w-3.5" />
          確認展開參考答案與陷阱解析
        </button>
      </div>
    );
  }

  const resolutionMap = new Map(
    (answerKey.trap_resolutions || []).map((r) => [r.trap_id, r.resolution])
  );

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between rounded-md border border-[#E6E3DA] bg-[#FAF9F5] px-4 py-2.5">
        <span className="text-xs font-semibold text-[#0F2942]">
          已展開參考答案與評分剖析
        </span>
        <button
          type="button"
          onClick={onToggleReveal}
          className="inline-flex items-center gap-1 rounded border border-[#D5D0C3] bg-white px-2.5 py-1 text-[11px] font-medium text-[#525B65] hover:text-[#0F2942]"
        >
          <EyeOff className="h-3 w-3" />
          重新隱藏
        </button>
      </div>

      {/* Non-Unique Stance Fairness */}
      <div className="rounded-md border border-[#C5D5E6] bg-[#EAF0F6]/65 p-4 text-xs">
        <div className="flex items-center gap-1.5 font-semibold text-[#0F2942]">
          <Scale className="h-4 w-4" />
          立場非唯一評分原則
        </div>
        <p className="mt-1 leading-relaxed text-[#1C232B]">
          {answerKey.non_unique_stance_note}
        </p>
        <div className="mt-2 rounded bg-white/80 px-3 py-2 text-[#0F2942]">
          <strong>示範立場摘要：</strong>
          {answerKey.recommended_stance_summary}
        </div>
      </div>

      {/* Planted Traps & Resolutions */}
      {plantedTraps.length > 0 && (
        <section className="rounded-md border border-[#FECACA] bg-white p-4">
          <h3 className="flex items-center gap-1.5 font-editorial text-sm font-bold text-[#B91C1C]">
            <ShieldAlert className="h-4 w-4" />
            本題預設分析陷阱與拆解 ({plantedTraps.length})
          </h3>
          <div className="mt-3 space-y-3">
            {plantedTraps.map((trap) => {
              const resText = resolutionMap.get(trap.trap_id);
              return (
                <div
                  key={trap.trap_id}
                  className="rounded-md border border-[#EDEAE1] bg-[#FAF9F5] p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-[#0F2942]">{trap.title}</span>
                    <span className="rounded-sm border border-[#FECACA] bg-[#FEF2F2] px-2 py-0.5 text-[10px] font-semibold text-[#B91C1C]">
                      {getTrapTypeLabel(trap.trap_type)}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-[#78808A]">
                    埋設位置：{trap.embedded_location}
                  </p>
                  <div className="mt-2 grid gap-2 sm:grid-cols-2">
                    <div className="rounded border border-[#FDE68A] bg-[#FFFBEB] p-2">
                      <div className="font-semibold text-[#B45309]">
                        考生常見誤區
                      </div>
                      <p className="mt-0.5 leading-relaxed text-[#1C232B]">
                        {trap.common_mistake}
                      </p>
                    </div>
                    <div className="rounded border border-[#A7F3D0] bg-[#ECFDF5] p-2">
                      <div className="font-semibold text-[#166534]">
                        高分拆解要點
                      </div>
                      <p className="mt-0.5 leading-relaxed text-[#1C232B]">
                        {resText || trap.expected_insight}
                      </p>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* Full Model Essay */}
      <section className="rounded-md border border-[#E6E3DA] bg-white p-4">
        <h3 className="flex items-center gap-1.5 font-editorial text-sm font-bold text-[#0F2942]">
          <BookOpen className="h-4 w-4" />
          示範高分範文
        </h3>
        <div className="mt-3 space-y-3 text-sm leading-7 text-[#1C232B]">
          {answerKey.model_essay_paragraphs.map((para, idx) => (
            <p key={`model-p-${idx}`} className="whitespace-pre-line">
              {para}
            </p>
          ))}
        </div>
      </section>

      {/* Alternative Stance Outline */}
      {answerKey.alternative_stance_outline.length > 0 && (
        <section className="rounded-md border border-[#E6E3DA] bg-white p-4">
          <h3 className="font-editorial text-sm font-bold text-[#0F2942]">
            對立／替代立場高分大綱
          </h3>
          <ul className="mt-2.5 list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-[#1C232B]">
            {answerKey.alternative_stance_outline.map((item, i) => (
              <li key={`alt-${i}`}>{item}</li>
            ))}
          </ul>
        </section>
      )}

      {/* Marking Analysis Sections */}
      {answerKey.marking_analysis_sections.length > 0 && (
        <section className="rounded-md border border-[#E6E3DA] bg-white p-4">
          <h3 className="flex items-center gap-1.5 font-editorial text-sm font-bold text-[#0F2942]">
            <AlertTriangle className="h-4 w-4 text-[#B45309]" />
            評卷重點與區分度解析
          </h3>
          <div className="mt-3 space-y-3">
            {answerKey.marking_analysis_sections.map((sec, idx) => (
              <div
                key={`mark-${idx}`}
                className="border-l-2 border-[#0F2942] pl-3 text-xs"
              >
                <div className="font-semibold text-[#0F2942]">{sec.heading}</div>
                <p className="mt-1 whitespace-pre-line leading-relaxed text-[#525B65]">
                  {sec.content}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

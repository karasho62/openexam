"use client";

import React from "react";
import { Compass, Layers, Lightbulb, MessageSquareQuote } from "lucide-react";
import type { FrameworkScaffold } from "@/lib/types";

interface FrameworkScaffoldPanelProps {
  scaffold: FrameworkScaffold | null;
}

export function FrameworkScaffoldPanel({ scaffold }: FrameworkScaffoldPanelProps) {
  if (!scaffold) {
    return (
      <div className="rounded-md border border-dashed border-[#D5D0C3] bg-[#FAF9F5] p-6 text-center text-xs text-[#525B65]">
        本試卷為「實戰模式 (Realistic)」，未附預設 EO 框架腳手架。如需結構化寫作引導，可於主頁生成「基礎框架 (Foundation)」模擬卷。
      </div>
    );
  }

  const dimensionEntries = Object.entries(scaffold.pros_cons_dimensions || {});

  return (
    <div className="space-y-4">
      {/* 5-Layer Essay Outline */}
      <section className="rounded-md border border-[#E6E3DA] bg-white p-4">
        <h3 className="flex items-center gap-1.5 font-editorial text-sm font-bold text-[#0F2942]">
          <Layers className="h-4 w-4 text-[#0F2942]" />
          五層次 EO 政策論述大綱
        </h3>
        <ol className="mt-3 space-y-2">
          {scaffold.five_layer_outline.map((layer, idx) => (
            <li
              key={`layer-${idx}`}
              className="flex items-start gap-2.5 rounded-sm bg-[#FAF9F5] px-3 py-2 text-xs leading-relaxed text-[#1C232B]"
            >
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#0F2942] font-mono text-[10px] font-bold text-white tabular-nums">
                {idx + 1}
              </span>
              <span>{layer}</span>
            </li>
          ))}
        </ol>
      </section>

      {/* 4-Dimension Pros/Cons */}
      {dimensionEntries.length > 0 && (
        <section className="rounded-md border border-[#E6E3DA] bg-white p-4">
          <h3 className="flex items-center gap-1.5 font-editorial text-sm font-bold text-[#0F2942]">
            <Compass className="h-4 w-4 text-[#0D9488]" />
            四維度利弊權衡切入點
          </h3>
          <div className="mt-3 grid gap-2.5 sm:grid-cols-2">
            {dimensionEntries.map(([dim, points]) => (
              <div
                key={dim}
                className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] p-3"
              >
                <div className="text-xs font-bold text-[#0F2942]">{dim}</div>
                <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-[#525B65]">
                  {points.map((pt, i) => (
                    <li key={`${dim}-${i}`}>{pt}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Recommendation Toolkit */}
      {scaffold.recommendation_toolkit.length > 0 && (
        <section className="rounded-md border border-[#E6E3DA] bg-white p-4">
          <h3 className="flex items-center gap-1.5 font-editorial text-sm font-bold text-[#0F2942]">
            <Lightbulb className="h-4 w-4 text-[#B45309]" />
            政策建議工具箱（具法定與執行條件）
          </h3>
          <ul className="mt-2.5 space-y-1.5 text-xs text-[#1C232B]">
            {scaffold.recommendation_toolkit.map((rec, i) => (
              <li
                key={`rec-${i}`}
                className="flex items-start gap-2 rounded-sm bg-[#FAF9F5] px-3 py-1.5"
              >
                <span className="font-mono text-[#0F2942]">▪</span>
                <span>{rec}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Public Consensus & Useful Connectors */}
      <div className="grid gap-3 sm:grid-cols-2">
        {scaffold.public_consensus_note && (
          <div className="rounded-md border border-[#C5D5E6] bg-[#EAF0F6]/60 p-3.5 text-xs text-[#0F2942]">
            <div className="font-semibold">社會共識與風險邊界提示</div>
            <p className="mt-1 leading-relaxed text-[#1C232B]">
              {scaffold.public_consensus_note}
            </p>
          </div>
        )}

        {scaffold.useful_connectors.length > 0 && (
          <div className="rounded-md border border-[#E6E3DA] bg-white p-3.5 text-xs">
            <div className="flex items-center gap-1.5 font-semibold text-[#0F2942]">
              <MessageSquareQuote className="h-3.5 w-3.5" />
              常用公文承轉語
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {scaffold.useful_connectors.map((c, i) => (
                <span
                  key={`conn-${i}`}
                  className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] px-2 py-0.5 text-[11px] text-[#1C232B]"
                >
                  {c}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

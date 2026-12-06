import React from "react";
import { getTensionMeta } from "@/lib/exam-utils";

interface TensionBadgeProps {
  tensionId: string;
  showSubtext?: boolean;
  size?: "sm" | "md";
}

export function TensionBadge({
  tensionId,
  showSubtext = false,
  size = "sm",
}: TensionBadgeProps) {
  const meta = getTensionMeta(tensionId);
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-sm border font-medium ${meta.badgeClass} ${
        size === "sm" ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-xs"
      }`}
      title={`${meta.nameZh} · ${meta.nameEn} (${meta.tensionZh})`}
    >
      <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${meta.dotClass}`} />
      <span>{meta.nameZh}</span>
      {showSubtext && (
        <span className="opacity-75">· {meta.tensionZh}</span>
      )}
    </span>
  );
}

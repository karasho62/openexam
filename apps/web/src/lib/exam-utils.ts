/**
 * Pure deterministic client-side exam utilities for HK JRE simulation:
 * - 3-hour countdown timer formatting & phase split presets (90/90 vs 60/60/20/20/20)
 * - Chinese character counter & 300-char HK JRE manuscript sheet estimator
 * - English word count & average sentence length meter (>22 words/sentence warning)
 * - Tension archetype, trap type, rating, and grading band metadata
 */

import type {
  ParagraphRating,
  PlantedTrapType,
  TensionArchetypeId,
  TrapCheckStatus,
} from "./types";

export const TOTAL_EXAM_SECONDS = 180 * 60; // 3 hours = 10,800s
export const HK_MANUSCRIPT_CHARS_PER_PAGE = 300;
export const EN_SENTENCE_LENGTH_THRESHOLD = 22;

export type TimerPresetId = "equal_90_90" | "eo_60_60_20_20_20";

export interface TimerPhase {
  id: string;
  labelZh: string;
  labelEn: string;
  durationSeconds: number;
  questionFocus: "cn" | "en" | "review";
}

export interface TimerPreset {
  id: TimerPresetId;
  nameZh: string;
  shortLabel: string;
  descriptionZh: string;
  phases: TimerPhase[];
}

export const TIMER_PRESETS: Record<TimerPresetId, TimerPreset> = {
  equal_90_90: {
    id: "equal_90_90",
    nameZh: "90 / 90 均分策略",
    shortLabel: "90/90",
    descriptionZh: "中文卷 90 分鐘 · 英文卷 90 分鐘",
    phases: [
      {
        id: "cn_full",
        labelZh: "中文卷作答 (90m)",
        labelEn: "Chinese Policy Essay",
        durationSeconds: 90 * 60,
        questionFocus: "cn",
      },
      {
        id: "en_full",
        labelZh: "英文卷作答 (90m)",
        labelEn: "English Case Analysis",
        durationSeconds: 90 * 60,
        questionFocus: "en",
      },
    ],
  },
  eo_60_60_20_20_20: {
    id: "eo_60_60_20_20_20",
    nameZh: "60/60/20/20/20 分段審題策略",
    shortLabel: "60/60/20/20/20",
    descriptionZh: "審題大綱 20m → 中文 60m → 英文審題 20m → 英文 60m → 校對補漏 20m",
    phases: [
      {
        id: "cn_plan",
        labelZh: "中文審題與列綱 (20m)",
        labelEn: "CN Analysis & Outline",
        durationSeconds: 20 * 60,
        questionFocus: "cn",
      },
      {
        id: "cn_draft",
        labelZh: "中文正稿書寫 (60m)",
        labelEn: "CN Drafting",
        durationSeconds: 60 * 60,
        questionFocus: "cn",
      },
      {
        id: "en_plan",
        labelZh: "英文讀檔與拆陷阱 (20m)",
        labelEn: "EN Data File & Outline",
        durationSeconds: 20 * 60,
        questionFocus: "en",
      },
      {
        id: "en_draft",
        labelZh: "英文正稿書寫 (60m)",
        labelEn: "EN Drafting",
        durationSeconds: 60 * 60,
        questionFocus: "en",
      },
      {
        id: "final_review",
        labelZh: "雙卷覆核與補漏 (20m)",
        labelEn: "Final Proofread & Math Check",
        durationSeconds: 20 * 60,
        questionFocus: "review",
      },
    ],
  },
};

export interface TimerPhaseStatus {
  phaseIndex: number;
  totalPhases: number;
  phase: TimerPhase;
  phaseElapsedSeconds: number;
  phaseRemainingSeconds: number;
  overallProgressPercent: number;
  isOvertime: boolean;
}

/**
 * Formats seconds (clamped at >= 0 unless negative requested) as HH:MM:SS.
 */
export function formatCountdown(totalSeconds: number): string {
  const isNegative = totalSeconds < 0;
  const clamped = Math.abs(Math.floor(totalSeconds));
  const hours = Math.floor(clamped / 3600);
  const minutes = Math.floor((clamped % 3600) / 60);
  const seconds = clamped % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${isNegative ? "-" : ""}${pad(hours)}:${pad(minutes)}:${pad(seconds)}`;
}

/**
 * Computes the active phase for a given elapsed time and preset.
 */
export function getCurrentTimerPhase(
  elapsedSeconds: number,
  presetId: TimerPresetId,
  totalDurationSeconds = TOTAL_EXAM_SECONDS
): TimerPhaseStatus {
  const preset = TIMER_PRESETS[presetId] ?? TIMER_PRESETS.equal_90_90;
  const safeElapsed = Math.max(0, Math.floor(elapsedSeconds));
  const isOvertime = safeElapsed >= totalDurationSeconds;
  const overallProgressPercent = Math.min(
    100,
    Math.round((safeElapsed / Math.max(1, totalDurationSeconds)) * 100)
  );

  let cumulative = 0;
  for (let i = 0; i < preset.phases.length; i += 1) {
    const phase = preset.phases[i];
    const phaseEnd = cumulative + phase.durationSeconds;
    if (safeElapsed < phaseEnd || i === preset.phases.length - 1) {
      const phaseElapsed = Math.max(0, safeElapsed - cumulative);
      const phaseRemaining = Math.max(0, phase.durationSeconds - phaseElapsed);
      return {
        phaseIndex: i,
        totalPhases: preset.phases.length,
        phase,
        phaseElapsedSeconds: phaseElapsed,
        phaseRemainingSeconds: phaseRemaining,
        overallProgressPercent,
        isOvertime,
      };
    }
    cumulative = phaseEnd;
  }

  const lastPhase = preset.phases[preset.phases.length - 1];
  return {
    phaseIndex: preset.phases.length - 1,
    totalPhases: preset.phases.length,
    phase: lastPhase,
    phaseElapsedSeconds: lastPhase.durationSeconds,
    phaseRemainingSeconds: 0,
    overallProgressPercent: 100,
    isOvertime: true,
  };
}

/**
 * Counts non-whitespace characters for Traditional Chinese JRE manuscript estimation.
 * Includes CJK characters, Chinese punctuation, numbers, and ASCII letters (excluding spaces/newlines).
 */
export function countChineseChars(text: string): number {
  if (!text) return 0;
  const stripped = text.replace(/\s+/g, "");
  return stripped.length;
}

export interface ManuscriptEstimate {
  charCount: number;
  pages: number;
  formattedPages: string;
  paragraphCount: number;
}

/**
 * Estimates HK JRE 300-character manuscript sheet pages.
 */
export function estimateManuscriptPages(
  text: string,
  charsPerPage = HK_MANUSCRIPT_CHARS_PER_PAGE
): ManuscriptEstimate {
  const charCount = countChineseChars(text);
  const pages = charsPerPage > 0 ? charCount / charsPerPage : 0;
  const paragraphCount = text
    .split(/\n\s*\n|\n/)
    .map((p) => p.trim())
    .filter(Boolean).length;

  return {
    charCount,
    pages,
    formattedPages: pages.toFixed(1),
    paragraphCount,
  };
}

export interface EnglishEssayMetrics {
  wordCount: number;
  sentenceCount: number;
  avgSentenceLength: number;
  isSentenceTooLong: boolean;
  paragraphCount: number;
}

/**
 * Computes English word count, sentence count, and average sentence length.
 * Flags avgSentenceLength > 22 words/sentence per HK civil-service prose guardrails.
 */
export function analyzeEnglishEssay(text: string): EnglishEssayMetrics {
  const trimmed = text.trim();
  if (!trimmed) {
    return {
      wordCount: 0,
      sentenceCount: 0,
      avgSentenceLength: 0,
      isSentenceTooLong: false,
      paragraphCount: 0,
    };
  }

  const words = trimmed.match(/[A-Za-z0-9]+(?:['’.-][A-Za-z0-9]+)*/g) ?? [];
  const wordCount = words.length;

  // Split by sentence-ending punctuation (. ! ?) ignoring common decimal numbers (e.g., 12.5%)
  const cleanedForSentences = trimmed.replace(/\b\d+\.\d+\b/g, "0");
  const rawSentences = cleanedForSentences
    .split(/[.!?]+(?:\s+|$)/)
    .map((s) => s.trim())
    .filter((s) => /[A-Za-z0-9]/.test(s));

  const sentenceCount = rawSentences.length > 0 ? rawSentences.length : wordCount > 0 ? 1 : 0;
  const avgSentenceLength =
    sentenceCount > 0 ? Number((wordCount / sentenceCount).toFixed(1)) : 0;

  const paragraphCount = trimmed
    .split(/\n\s*\n|\n/)
    .map((p) => p.trim())
    .filter(Boolean).length;

  return {
    wordCount,
    sentenceCount,
    avgSentenceLength,
    isSentenceTooLong: avgSentenceLength > EN_SENTENCE_LENGTH_THRESHOLD,
    paragraphCount,
  };
}

// ---- Tension Archetypes ----

export interface TensionMeta {
  id: TensionArchetypeId;
  nameZh: string;
  nameEn: string;
  tensionZh: string;
  badgeClass: string;
  dotClass: string;
}

export const TENSION_LIST: TensionMeta[] = [
  {
    id: "welfare_distribution",
    nameZh: "民生與福利分配",
    nameEn: "Welfare & Distribution",
    tensionZh: "公平 vs 效率",
    badgeClass: "bg-[#EAF0F6] text-[#0F2942] border-[#C5D5E6]",
    dotClass: "bg-[#0F2942]",
  },
  {
    id: "economy_industry",
    nameZh: "經濟與產業政策",
    nameEn: "Economy & Industry",
    tensionZh: "效率 vs 長遠競爭力",
    badgeClass: "bg-[#ECFDF5] text-[#166534] border-[#BBF7D0]",
    dotClass: "bg-[#166534]",
  },
  {
    id: "regulation_freedom",
    nameZh: "規管與自由張力",
    nameEn: "Regulation vs Freedom",
    tensionZh: "公共保障 vs 選擇自由",
    badgeClass: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]",
    dotClass: "bg-[#B45309]",
  },
  {
    id: "resources_environment",
    nameZh: "公共資源與環境",
    nameEn: "Resources & Environment",
    tensionZh: "發展 vs 可持續性",
    badgeClass: "bg-[#F0FDFA] text-[#0F766E] border-[#99F6E4]",
    dotClass: "bg-[#0D9488]",
  },
  {
    id: "social_consensus",
    nameZh: "社會共識與價值衝突",
    nameEn: "Social Consensus & Values",
    tensionZh: "個人自由 vs 社會規範",
    badgeClass: "bg-[#F5F3FF] text-[#4C1D95] border-[#DDD6FE]",
    dotClass: "bg-[#5B21B6]",
  },
  {
    id: "tech_new_economy",
    nameZh: "科技與新經濟監管",
    nameEn: "Tech & New Economy",
    tensionZh: "創新效率 vs 從業員生計",
    badgeClass: "bg-[#FEF2F2] text-[#991B1B] border-[#FECACA]",
    dotClass: "bg-[#B91C1C]",
  },
];

export const TENSION_MAP: Record<string, TensionMeta> = Object.fromEntries(
  TENSION_LIST.map((item) => [item.id, item])
);

export function getTensionMeta(id: string): TensionMeta {
  return (
    TENSION_MAP[id] ?? {
      id: "welfare_distribution",
      nameZh: id,
      nameEn: id,
      tensionZh: "公共政策權衡",
      badgeClass: "bg-[#F3F1EA] text-[#1C232B] border-[#E6E3DA]",
      dotClass: "bg-[#525B65]",
    }
  );
}

// ---- Traps, Ratings, Bands ----

export const TRAP_TYPE_LABELS: Record<PlantedTrapType, string> = {
  denominator_mix: "分母混用陷阱",
  overlap_double_count: "重疊重複計算",
  cashflow_timing: "現金流時點錯配",
  statutory_power: "法定權限邊界",
  non_distinct_measures: "建議重疊不獨立",
  non_representative_sample: "樣本代表性偏差",
  incentive_distortion: "誘因扭曲效應",
  scope_time_mismatch: "口徑／時點錯配",
};

export function getTrapTypeLabel(trapType: string): string {
  return TRAP_TYPE_LABELS[trapType as PlantedTrapType] ?? trapType;
}

export function getTrapStatusMeta(status: TrapCheckStatus): {
  labelZh: string;
  labelEn: string;
  badgeClass: string;
} {
  switch (status) {
    case "handled":
      return {
        labelZh: "準確識別並拆解",
        labelEn: "Handled",
        badgeClass: "bg-[#ECFDF5] text-[#166534] border-[#A7F3D0]",
      };
    case "partially_handled":
      return {
        labelZh: "部分提及",
        labelEn: "Partial",
        badgeClass: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]",
      };
    case "missed":
      return {
        labelZh: "未有觸及",
        labelEn: "Missed",
        badgeClass: "bg-[#F3F1EA] text-[#525B65] border-[#D5D0C3]",
      };
    case "fell_into_trap":
      return {
        labelZh: "誤墮陷阱",
        labelEn: "Fell Into Trap",
        badgeClass: "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]",
      };
  }
}

export function getRatingStyle(rating: ParagraphRating): {
  labelZh: string;
  borderClass: string;
  badgeClass: string;
} {
  switch (rating) {
    case "strong":
      return {
        labelZh: "論述扎實",
        borderClass: "border-l-[#166534]",
        badgeClass: "bg-[#ECFDF5] text-[#166534] border-[#A7F3D0]",
      };
    case "improvable":
      return {
        labelZh: "可再深化",
        borderClass: "border-l-[#B45309]",
        badgeClass: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]",
      };
    case "flaw":
      return {
        labelZh: "關鍵缺漏／偏誤",
        borderClass: "border-l-[#B91C1C]",
        badgeClass: "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]",
      };
  }
}

export function getBandStyle(band: string): string {
  if (band.startsWith("A")) {
    return "bg-[#ECFDF5] text-[#166534] border-[#A7F3D0]";
  }
  if (band.startsWith("B")) {
    return "bg-[#EAF0F6] text-[#0F2942] border-[#C5D5E6]";
  }
  if (band.startsWith("C")) {
    return "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]";
  }
  return "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]";
}

export function formatDateHK(isoString?: string | null): string {
  if (!isoString) return "—";
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return isoString;
  return d.toLocaleDateString("zh-HK", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
}

export function formatDateTimeHK(isoString?: string | null): string {
  if (!isoString) return "—";
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return isoString;
  return d.toLocaleString("zh-HK", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export const LLM_STAGE_LABELS: Record<
  string,
  { nameZh: string; descZh: string }
> = {
  fast_screen: {
    nameZh: "快篩與熱點聚類",
    descZh: "新聞去重、政策分類與可考性評分",
  },
  blueprint: {
    nameZh: "題目藍圖與陷阱設計",
    descZh: "設計分母口徑、多檔案張力與預設陷阱",
  },
  paper_draft: {
    nameZh: "雙語正卷撰寫",
    descZh: "生成中文政策題與英文多檔案個案題",
  },
  answer_key: {
    nameZh: "雙立場範文與評分解析",
    descZh: "編製完整範文、反方大綱與陷阱拆解",
  },
  grader: {
    nameZh: "逐段 AI 批改引擎",
    descZh: "六維評分、EO 寫作檢核與紅筆逐段改寫",
  },
};

export const RUBRIC_DIMENSION_LABELS: Record<string, string> = {
  issue_framing_stance: "問題界定與條件式立場清晰度 · Problem Framing & Stance",
  task_coverage_framing: "審題覆蓋與問題界定 · Task Coverage & Framing",
  stance_tradeoff_clarity: "立場清晰度與政策權衡 · Stance & Trade-off Clarity",
  quantitative_denominator_accuracy:
    "數據解讀與分母口徑準確度 · Quantitative & Denominator Accuracy",
  multi_stakeholder_steelmanning:
    "多方持份者權衡與反方剖析 · Multi-Stakeholder Steelmanning",
  statutory_fiscal_feasibility:
    "法定權限、財政及執行可行性 · Statutory & Fiscal Feasibility",
  distinct_recommendations:
    "建議方案互補性與落地細節 · Distinctness & Concrete Design",
  evidence_boundaries: "證據邊界（不編造數據） · Evidence Boundaries",
  civil_service_prose_structure:
    "篇章結構與政務公文語體 · Structure & Civil-Service Register",
};

export function getRubricDimensionLabel(dimensionIdOrName: string): string {
  return RUBRIC_DIMENSION_LABELS[dimensionIdOrName] ?? dimensionIdOrName;
}

/**
 * Validates that a URL uses an explicit http: or https: scheme.
 * Returns the normalized URL string if safe, or null for javascript:, data:, or malformed inputs.
 */
export function safeExternalUrl(url?: string | null): string | null {
  if (!url) return null;
  const trimmed = url.trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === "https:" || parsed.protocol === "http:") {
      return parsed.toString();
    }
    return null;
  } catch {
    return null;
  }
}

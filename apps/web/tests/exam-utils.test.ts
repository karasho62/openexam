import { describe, expect, it } from "vitest";
import {
  analyzeEnglishEssay,
  countChineseChars,
  estimateManuscriptPages,
  formatCountdown,
  getCurrentTimerPhase,
  getRubricDimensionLabel,
  getTensionMeta,
  RUBRIC_DIMENSION_LABELS,
  safeExternalUrl,
  TENSION_LIST,
  TIMER_PRESETS,
} from "@/lib/exam-utils";

describe("exam-utils: 3-hour timer formatting & phase presets", () => {
  it("formats countdown seconds accurately into HH:MM:SS", () => {
    expect(formatCountdown(10800)).toBe("03:00:00");
    expect(formatCountdown(5400)).toBe("01:30:00");
    expect(formatCountdown(65)).toBe("00:01:05");
    expect(formatCountdown(0)).toBe("00:00:00");
    expect(formatCountdown(-75)).toBe("-00:01:15");
  });

  it("computes 90/90 split phases cleanly", () => {
    const start = getCurrentTimerPhase(0, "equal_90_90");
    expect(start.phaseIndex).toBe(0);
    expect(start.phase.id).toBe("cn_full");
    expect(start.phaseRemainingSeconds).toBe(5400);
    expect(start.isOvertime).toBe(false);

    const secondHalf = getCurrentTimerPhase(5400, "equal_90_90");
    expect(secondHalf.phaseIndex).toBe(1);
    expect(secondHalf.phase.id).toBe("en_full");
    expect(secondHalf.phaseRemainingSeconds).toBe(5400);
    expect(secondHalf.overallProgressPercent).toBe(50);
  });

  it("computes 60/60/20/20/20 segmented strategy split phases accurately", () => {
    expect(TIMER_PRESETS.eo_60_60_20_20_20.nameZh).toBe("60/60/20/20/20 分段審題策略");
    // 0-20m: CN outline
    expect(getCurrentTimerPhase(600, "eo_60_60_20_20_20").phase.id).toBe("cn_plan");
    // 20-80m: CN draft
    expect(getCurrentTimerPhase(20 * 60, "eo_60_60_20_20_20").phase.id).toBe("cn_draft");
    // 80-100m: EN outline
    expect(getCurrentTimerPhase(85 * 60, "eo_60_60_20_20_20").phase.id).toBe("en_plan");
    // 100-160m: EN draft
    expect(getCurrentTimerPhase(110 * 60, "eo_60_60_20_20_20").phase.id).toBe("en_draft");
    // 160-180m: final proofread
    const finalStage = getCurrentTimerPhase(170 * 60, "eo_60_60_20_20_20");
    expect(finalStage.phase.id).toBe("final_review");
    expect(finalStage.phaseRemainingSeconds).toBe(10 * 60);

    const overtime = getCurrentTimerPhase(185 * 60, "eo_60_60_20_20_20");
    expect(overtime.isOvertime).toBe(true);
    expect(overtime.overallProgressPercent).toBe(100);
  });
});

describe("exam-utils: Chinese 300-char manuscript estimator", () => {
  it("counts non-whitespace characters and calculates 300-char page ratio", () => {
    const sample = "香港政府推動公共政策改革，必須平衡財政可持續性與基層市民福祉。\n\n同時須審慎檢視法定權限。";
    const expectedChars = sample.replace(/\s+/g, "").length;
    expect(countChineseChars(sample)).toBe(expectedChars);

    const exact600 = "政".repeat(600);
    const est = estimateManuscriptPages(exact600);
    expect(est.charCount).toBe(600);
    expect(est.pages).toBe(2);
    expect(est.formattedPages).toBe("2.0");

    const est450 = estimateManuscriptPages("策".repeat(450));
    expect(est450.formattedPages).toBe("1.5");
  });
});

describe("exam-utils: English word count & average sentence length meter", () => {
  it("calculates concise civil-service prose without flagging <= 22 words/sentence", () => {
    const essay =
      "The Bureau should adopt a phased licensing regime. Initial data shows a 12.5% shortfall in peak hours. Targeted subsidies can mitigate transition costs.";
    const metrics = analyzeEnglishEssay(essay);
    expect(metrics.sentenceCount).toBe(3);
    expect(metrics.wordCount).toBe(23);
    expect(metrics.avgSentenceLength).toBeLessThanOrEqual(22);
    expect(metrics.isSentenceTooLong).toBe(false);
  });

  it("flags overly long sentences exceeding 22 words per sentence", () => {
    const longSentence =
      "Notwithstanding the preliminary consultation submissions received from multiple district representatives and transport trade associations across Hong Kong, the proposed statutory framework appears to impose disproportionate compliance obligations on small operators without establishing an equitable transitional financing mechanism.";
    const metrics = analyzeEnglishEssay(longSentence);
    expect(metrics.sentenceCount).toBe(1);
    expect(metrics.wordCount).toBeGreaterThan(22);
    expect(metrics.avgSentenceLength).toBeGreaterThan(22);
    expect(metrics.isSentenceTooLong).toBe(true);
  });

  it("handles empty input safely", () => {
    const empty = analyzeEnglishEssay("   ");
    expect(empty.wordCount).toBe(0);
    expect(empty.avgSentenceLength).toBe(0);
    expect(empty.isSentenceTooLong).toBe(false);
  });
});

describe("exam-utils: Tension archetype metadata", () => {
  it("exposes all 6 HK JRE tension archetypes with Chinese & English metadata", () => {
    expect(TENSION_LIST).toHaveLength(6);
    const welfare = getTensionMeta("welfare_distribution");
    expect(welfare.nameZh).toBe("民生與福利分配");
    expect(welfare.nameEn).toBe("Welfare & Distribution");
    expect(welfare.tensionZh).toContain("公平");

    const fallback = getTensionMeta("unknown_archetype");
    expect(fallback.nameZh).toBe("unknown_archetype");
  });
});

describe("exam-utils: safeExternalUrl validation", () => {
  it("allows valid https and http URLs and returns normalized URL strings", () => {
    expect(safeExternalUrl("https://www.info.gov.hk/gia/general/202604/01.htm")).toBe(
      "https://www.info.gov.hk/gia/general/202604/01.htm"
    );
    expect(safeExternalUrl("  http://example.hk/rss.xml  ")).toBe(
      "http://example.hk/rss.xml"
    );
  });

  it("rejects javascript:, data:, non-http protocols, and invalid strings", () => {
    expect(safeExternalUrl("javascript:alert(1)")).toBeNull();
    expect(safeExternalUrl("JAVASCRIPT:alert(document.cookie)")).toBeNull();
    expect(safeExternalUrl("data:text/html,<script>alert(1)</script>")).toBeNull();
    expect(safeExternalUrl("vbscript:msgbox(1)")).toBeNull();
    expect(safeExternalUrl("ftp://files.example.hk/report.pdf")).toBeNull();
    expect(safeExternalUrl("/papers/1")).toBeNull();
    expect(safeExternalUrl("not a url")).toBeNull();
    expect(safeExternalUrl("")).toBeNull();
    expect(safeExternalUrl("   ")).toBeNull();
    expect(safeExternalUrl(null)).toBeNull();
    expect(safeExternalUrl(undefined)).toBeNull();
  });
});

describe("exam-utils: rubric dimension label mapping", () => {
  it("maps both existing and aligned spec dimension IDs to bilingual labels", () => {
    expect(getRubricDimensionLabel("evidence_boundaries")).toBe(
      "證據邊界（不編造數據） · Evidence Boundaries"
    );
    const expectedIds = [
      "evidence_boundaries",
      "task_coverage_framing",
      "stance_tradeoff_clarity",
      "quantitative_denominator_accuracy",
      "multi_stakeholder_steelmanning",
      "statutory_fiscal_feasibility",
      "distinct_recommendations",
      "civil_service_prose_structure",
      "issue_framing_stance",
    ];
    for (const id of expectedIds) {
      expect(RUBRIC_DIMENSION_LABELS[id]).toBeTruthy();
      expect(getRubricDimensionLabel(id)).toBe(RUBRIC_DIMENSION_LABELS[id]);
    }
  });

  it("falls back cleanly to raw input for unknown dimension names", () => {
    expect(getRubricDimensionLabel("custom_dimension")).toBe("custom_dimension");
  });
});

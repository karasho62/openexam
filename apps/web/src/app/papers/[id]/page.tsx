"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Clock,
  Compass,
  Download,
  ExternalLink,
  FileSpreadsheet,
  KeyRound,
  Loader2,
  Pause,
  PenLine,
  PenTool,
  Play,
  RotateCcw,
  Save,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { api, ApiError, getPaperPdfUrl } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import {
  analyzeEnglishEssay,
  estimateManuscriptPages,
  formatCountdown,
  getCurrentTimerPhase,
  getRatingStyle,
  safeExternalUrl,
  TIMER_PRESETS,
  TOTAL_EXAM_SECONDS,
  type TimerPresetId,
} from "@/lib/exam-utils";
import type {
  ExamPaperDetail,
  JREGradingReport,
  QuestionKey,
} from "@/lib/types";
import { StructuredTableView } from "@/components/StructuredTableView";
import { TensionBadge } from "@/components/TensionBadge";
import { VerificationModal } from "@/components/exam/VerificationModal";
import { FrameworkScaffoldPanel } from "@/components/exam/FrameworkScaffoldPanel";
import { AnswerKeyPanel } from "@/components/exam/AnswerKeyPanel";
import { CritiqueReportPanel } from "@/components/exam/CritiqueReportPanel";

function draftStorageKey(paperId: string | number, q: QuestionKey) {
  return `openexam_draft_${paperId}_${q}`;
}

export default function ExamSimulatorPage() {
  const params = useParams<{ id: string }>();
  const paperId = params?.id;
  const {
    authenticated,
    user,
    quota,
    isByokActive,
    setByokModalOpen,
    refreshAuth,
  } = useAuth();

  const [paper, setPaper] = useState<ExamPaperDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Question & Pane Tabs
  const [questionKey, setQuestionKey] = useState<QuestionKey>("cn");
  const [leftTab, setLeftTab] = useState<
    "materials" | "scaffold" | "answers" | "annotated"
  >("materials");
  const [rightTab, setRightTab] = useState<"write" | "critique">("write");
  const [activeFileIndex, setActiveFileIndex] = useState(0);
  const [revealedAnswers, setRevealedAnswers] = useState<
    Record<QuestionKey, boolean>
  >({ cn: false, en: false });
  const [verifyModalOpen, setVerifyModalOpen] = useState(false);

  // 3-Hour Exam Timer
  const [presetId, setPresetId] = useState<TimerPresetId>("eo_60_60_20_20_20");
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [timerRunning, setTimerRunning] = useState(false);

  // Drafts, Attempt IDs, and Grading Reports per Question
  const [drafts, setDrafts] = useState<Record<QuestionKey, string>>({
    cn: "",
    en: "",
  });
  const [attemptIds, setAttemptIds] = useState<
    Record<QuestionKey, number | undefined>
  >({ cn: undefined, en: undefined });
  const [gradingReports, setGradingReports] = useState<
    Record<
      QuestionKey,
      { report: JREGradingReport; persisted: boolean; essayText: string } | null
    >
  >({ cn: null, en: null });
  const [draftsHydrated, setDraftsHydrated] = useState(false);

  const [savingDraft, setSavingDraft] = useState(false);
  const [saveFeedback, setSaveFeedback] = useState<string | null>(null);
  const [gradingLoading, setGradingLoading] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const mountedRef = useRef(true);
  const lastCloudSavedRef = useRef<Record<QuestionKey, string>>({
    cn: "",
    en: "",
  });
  const elapsedSecondsRef = useRef(elapsedSeconds);
  const savingDraftRef = useRef(savingDraft);
  const gradingLoadingRef = useRef(gradingLoading);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    elapsedSecondsRef.current = elapsedSeconds;
  }, [elapsedSeconds]);

  useEffect(() => {
    savingDraftRef.current = savingDraft;
  }, [savingDraft]);

  useEffect(() => {
    gradingLoadingRef.current = gradingLoading;
  }, [gradingLoading]);

  // Fetch Paper
  useEffect(() => {
    if (!paperId) return;
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    void api
      .getPaper(paperId)
      .then((detail) => {
        if (!cancelled) {
          setPaper(detail);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(
            err instanceof ApiError
              ? err.detail
              : "無法載入試卷內容，請確認試卷編號是否正確。"
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [paperId]);

  // Load saved drafts (localStorage first, then server override if logged in)
  useEffect(() => {
    if (!paper) return;
    let cancelled = false;
    setDraftsHydrated(false);
    lastCloudSavedRef.current = { cn: "", en: "" };

    const nextDrafts: Record<QuestionKey, string> = { cn: "", en: "" };
    if (typeof window !== "undefined") {
      try {
        nextDrafts.cn =
          window.localStorage.getItem(draftStorageKey(paper.id, "cn")) || "";
        nextDrafts.en =
          window.localStorage.getItem(draftStorageKey(paper.id, "en")) || "";
      } catch {
        // ignore
      }
    }
    setDrafts(nextDrafts);
    setAttemptIds({ cn: undefined, en: undefined });
    setGradingReports({ cn: null, en: null });

    if (authenticated) {
      void api
        .listAttempts(paper.id)
        .then((res) => {
          if (cancelled) return;
          const updatedDrafts = { ...nextDrafts };
          const seenDraft: Record<QuestionKey, boolean> = {
            cn: false,
            en: false,
          };
          const nextAttemptIds: Record<QuestionKey, number | undefined> = {
            cn: undefined,
            en: undefined,
          };
          const nextGradings: Record<
            QuestionKey,
            { report: JREGradingReport; persisted: boolean; essayText: string } | null
          > = { cn: null, en: null };
          const nextRevealed: Record<QuestionKey, boolean> = {
            cn: false,
            en: false,
          };

          for (const att of res.items) {
            const qk = att.question_key;
            if (!seenDraft[qk] && att.draft_text) {
              seenDraft[qk] = true;
              updatedDrafts[qk] = att.draft_text;
              lastCloudSavedRef.current[qk] = att.draft_text;
            }
            if (att.status === "draft" && !nextAttemptIds[qk]) {
              nextAttemptIds[qk] = att.id;
            }
            if (!nextGradings[qk] && att.grading_json) {
              nextGradings[qk] = {
                report: att.grading_json,
                persisted: true,
                essayText: att.draft_text || updatedDrafts[qk] || "",
              };
              nextRevealed[qk] = true;
            }
          }
          setDrafts(updatedDrafts);
          setAttemptIds(nextAttemptIds);
          setGradingReports(nextGradings);
          setRevealedAnswers((prev) => ({
            cn: prev.cn || nextRevealed.cn,
            en: prev.en || nextRevealed.en,
          }));
        })
        .catch(() => {
          // Non-fatal; fallback to localStorage
        })
        .finally(() => {
          if (!cancelled) {
            setDraftsHydrated(true);
          }
        });
    } else {
      setDraftsHydrated(true);
    }

    return () => {
      cancelled = true;
    };
  }, [paper, authenticated]);

  // Debounced automatic cloud draft save (~3.5s after typing stops) for authenticated users
  useEffect(() => {
    if (!paper || !authenticated || !draftsHydrated) return;
    const activeQuestion = questionKey;
    const draftSnapshot = drafts[activeQuestion];
    if (draftSnapshot === lastCloudSavedRef.current[activeQuestion]) return;
    if (!draftSnapshot.trim() && !lastCloudSavedRef.current[activeQuestion]) return;

    let cancelled = false;
    const timerId = window.setTimeout(async () => {
      if (cancelled || savingDraftRef.current || gradingLoadingRef.current) {
        return;
      }
      savingDraftRef.current = true;
      setSavingDraft(true);
      try {
        const saved = await api.saveDraft({
          paper_id: paper.id,
          question_key: activeQuestion,
          draft_text: draftSnapshot,
          elapsed_seconds: elapsedSecondsRef.current,
        });
        if (!mountedRef.current) return;
        lastCloudSavedRef.current[activeQuestion] = draftSnapshot;
        if (!cancelled) {
          setAttemptIds((prev) => ({
            ...prev,
            [activeQuestion]: saved.status === "draft" ? saved.id : undefined,
          }));
          setSaveFeedback(
            `已自動同步至雲端 (${new Date().toLocaleTimeString("zh-HK", {
              hour: "2-digit",
              minute: "2-digit",
              hour12: false,
            })})`
          );
        }
      } catch {
        // Non-fatal; localStorage copy remains intact
      } finally {
        savingDraftRef.current = false;
        if (mountedRef.current) {
          setSavingDraft(false);
        }
      }
    }, 3500);

    return () => {
      cancelled = true;
      window.clearTimeout(timerId);
    };
  }, [paper, authenticated, draftsHydrated, questionKey, drafts]);

  // Live 1-second timer ticker
  useEffect(() => {
    if (!timerRunning) return;
    const interval = setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(interval);
  }, [timerRunning]);

  const totalExamDuration =
    (paper?.paper_json.duration_minutes || 180) * 60 || TOTAL_EXAM_SECONDS;
  const remainingSeconds = totalExamDuration - elapsedSeconds;
  const phaseStatus = useMemo(
    () => getCurrentTimerPhase(elapsedSeconds, presetId, totalExamDuration),
    [elapsedSeconds, presetId, totalExamDuration]
  );

  const currentText = drafts[questionKey];
  const cnMetrics = useMemo(
    () => estimateManuscriptPages(drafts.cn),
    [drafts.cn]
  );
  const enMetrics = useMemo(
    () => analyzeEnglishEssay(drafts.en),
    [drafts.en]
  );

  const handleTextChange = (value: string) => {
    setDrafts((prev) => ({ ...prev, [questionKey]: value }));
    if (paper && typeof window !== "undefined") {
      try {
        window.localStorage.setItem(draftStorageKey(paper.id, questionKey), value);
      } catch {
        // ignore
      }
    }
  };

  const handleSaveDraft = useCallback(async () => {
    if (!paper) return;
    savingDraftRef.current = true;
    setSavingDraft(true);
    setActionError(null);
    setSaveFeedback(null);

    if (typeof window !== "undefined") {
      try {
        window.localStorage.setItem(
          draftStorageKey(paper.id, questionKey),
          drafts[questionKey]
        );
      } catch {
        // ignore
      }
    }

    if (!authenticated) {
      savingDraftRef.current = false;
      setSavingDraft(false);
      setSaveFeedback("已暫存至瀏覽器本地（登入後可雲端同步）");
      return;
    }

    try {
      const draftSnapshot = drafts[questionKey];
      const saved = await api.saveDraft({
        paper_id: paper.id,
        question_key: questionKey,
        draft_text: draftSnapshot,
        elapsed_seconds: elapsedSeconds,
      });
      lastCloudSavedRef.current[questionKey] = draftSnapshot;
      setAttemptIds((prev) => ({
        ...prev,
        [questionKey]: saved.status === "draft" ? saved.id : undefined,
      }));
      setSaveFeedback(
        `已同步至伺服器 (${new Date().toLocaleTimeString("zh-HK", {
          hour: "2-digit",
          minute: "2-digit",
          hour12: false,
        })})`
      );
    } catch (err) {
      setActionError(
        err instanceof ApiError ? err.detail : "儲存草稿至伺服器失敗，但已備份於本地。"
      );
    } finally {
      savingDraftRef.current = false;
      setSavingDraft(false);
    }
  }, [paper, questionKey, drafts, authenticated, elapsedSeconds]);

  const handleGrade = async () => {
    if (!paper) return;
    const text = drafts[questionKey].trim();
    if (text.length < 30) {
      setActionError("請先輸入至少 30 字的政策作答內容，再提交 AI 逐段批改。");
      return;
    }

    setGradingLoading(true);
    setActionError(null);
    try {
      const res = await api.gradeEssay({
        paper_id: paper.id,
        question_key: questionKey,
        essay_text: text,
        elapsed_seconds: elapsedSeconds,
        attempt_id: attemptIds[questionKey],
      });
      if (res.persisted) {
        lastCloudSavedRef.current[questionKey] = drafts[questionKey];
      }
      // Once graded, unbind attempt_id so subsequent re-grades create a new attempt record
      setAttemptIds((prev) => ({
        ...prev,
        [questionKey]:
          res.attempt?.status === "draft" ? res.attempt.id : undefined,
      }));
      setGradingReports((prev) => ({
        ...prev,
        [questionKey]: {
          report: res.grading,
          persisted: res.persisted,
          essayText: text,
        },
      }));
      setRevealedAnswers((prev) => ({ ...prev, [questionKey]: true }));
      setLeftTab("annotated");
      setRightTab("critique");
      void refreshAuth();
    } catch (err) {
      if (err instanceof ApiError) {
        setActionError(err.detail);
      } else {
        setActionError("AI 批改請求失敗，請稍後再試或檢查金鑰設定。");
      }
    } finally {
      setGradingLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
        <div className="flex items-center gap-3 text-sm text-[#525B65]">
          <Loader2 className="h-5 w-5 animate-spin text-[#0F2942]" />
          正在載入模擬試卷與數據檔案...
        </div>
      </div>
    );
  }

  if (loadError || !paper) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
        <div className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-6 text-sm text-[#B91C1C]">
          <div className="flex items-center gap-2 font-bold">
            <AlertCircle className="h-5 w-5" />
            無法開啟試卷
          </div>
          <p className="mt-2 text-xs">{loadError || "找不到該模擬試卷。"}</p>
          <Link
            href="/"
            className="mt-4 inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-3.5 py-2 text-xs font-medium text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            返回每日試卷庫
          </Link>
        </div>
      </div>
    );
  }

  const cnQ = paper.paper_json.chinese_question;
  const enQ = paper.paper_json.english_question;
  const currentScaffold =
    questionKey === "cn" ? cnQ.framework_scaffold : enQ.framework_scaffold;
  const currentAnswerKey =
    questionKey === "cn"
      ? paper.answer_key_json.chinese_key
      : paper.answer_key_json.english_key;
  const currentTraps =
    questionKey === "cn" ? cnQ.planted_traps : enQ.planted_traps;
  const currentGrading = gradingReports[questionKey];
  const isAdmin = user?.role === "admin";
  const canGradeDirectly =
    isByokActive ||
    isAdmin ||
    (authenticated && (quota ? quota.grade_used < quota.grade_limit : true));

  return (
    <div className="flex flex-col">
      {/* Top Exam Control Bar */}
      <div className="sticky top-14 z-30 border-b border-[#D5D0C3] bg-white/95 shadow-[0_1px_2px_rgba(15,41,66,0.04)] backdrop-blur-sm">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
          {/* Left: Back + Paper Code + Q1/Q2 Switcher */}
          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/"
              className="inline-flex items-center gap-1 rounded border border-[#E6E3DA] bg-[#FAF9F5] px-2 py-1 text-xs text-[#525B65] hover:text-[#0F2942]"
              title="返回試卷庫"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">試卷庫</span>
            </Link>

            <span className="rounded-sm bg-[#0F2942] px-2 py-1 font-mono text-[11px] font-bold text-white">
              {paper.paper_code}
            </span>

            <div className="inline-flex rounded-md border border-[#D5D0C3] bg-[#FAF9F5] p-0.5">
              <button
                type="button"
                onClick={() => {
                  setQuestionKey("cn");
                  setActionError(null);
                }}
                className={`rounded px-3 py-1 text-xs font-semibold transition ${
                  questionKey === "cn"
                    ? "bg-[#0F2942] text-white shadow-xs"
                    : "text-[#525B65] hover:text-[#0F2942]"
                }`}
              >
                中文卷 (Q1)
              </button>
              <button
                type="button"
                onClick={() => {
                  setQuestionKey("en");
                  setActiveFileIndex(0);
                  setActionError(null);
                }}
                className={`rounded px-3 py-1 text-xs font-semibold transition ${
                  questionKey === "en"
                    ? "bg-[#0F2942] text-white shadow-xs"
                    : "text-[#525B65] hover:text-[#0F2942]"
                }`}
              >
                英文卷 (Q2)
              </button>
            </div>
          </div>

          {/* Center: Live 3-Hour Countdown Timer */}
          <div className="flex flex-wrap items-center gap-2 rounded-md border border-[#E6E3DA] bg-[#FAF9F5] px-3 py-1.5">
            <div className="flex items-center gap-2">
              <Clock
                className={`h-4 w-4 ${
                  remainingSeconds <= 600
                    ? "text-[#B91C1C]"
                    : timerRunning
                    ? "text-[#166534]"
                    : "text-[#0F2942]"
                }`}
              />
              <span
                className={`font-mono text-sm font-bold tabular-nums ${
                  remainingSeconds < 0
                    ? "text-[#B91C1C]"
                    : remainingSeconds <= 600
                    ? "text-[#B45309]"
                    : "text-[#0F2942]"
                }`}
              >
                {formatCountdown(remainingSeconds)}
              </span>
            </div>

            <span className="hidden h-4 w-px bg-[#D5D0C3] sm:inline-block" />

            <span
              className="hidden rounded-sm bg-white px-2 py-0.5 text-[11px] font-medium text-[#0F2942] border border-[#E6E3DA] xl:inline-flex items-center gap-1 tabular-nums"
              title={phaseStatus.phase.labelEn}
            >
              {phaseStatus.phase.labelZh} · 餘{" "}
              {formatCountdown(phaseStatus.phaseRemainingSeconds).slice(3)}
            </span>

            <select
              value={presetId}
              onChange={(e) => setPresetId(e.target.value as TimerPresetId)}
              aria-label="時間分配策略"
              className="rounded border border-[#D5D0C3] bg-white px-2 py-0.5 text-[11px] font-medium text-[#1C232B] focus:border-[#0F2942] focus:outline-none"
            >
              {Object.values(TIMER_PRESETS).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.shortLabel}
                </option>
              ))}
            </select>

            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setTimerRunning((r) => !r)}
                className={`inline-flex items-center gap-1 rounded px-2 py-1 text-[11px] font-semibold transition ${
                  timerRunning
                    ? "bg-[#B45309] text-white hover:bg-[#92400E]"
                    : "bg-[#166534] text-white hover:bg-[#14532D]"
                }`}
              >
                {timerRunning ? (
                  <>
                    <Pause className="h-3 w-3" />
                    暫停
                  </>
                ) : (
                  <>
                    <Play className="h-3 w-3" />
                    計時
                  </>
                )}
              </button>
              <button
                type="button"
                onClick={() => {
                  setTimerRunning(false);
                  setElapsedSeconds(0);
                }}
                className="rounded border border-[#D5D0C3] bg-white p-1 text-[#525B65] hover:text-[#0F2942]"
                title="重設計時器"
                aria-label="重設計時器"
              >
                <RotateCcw className="h-3 w-3" />
              </button>
            </div>
          </div>

          {/* Right: Verification Badge + PDF Exports */}
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setVerifyModalOpen(true)}
              className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-[11px] font-semibold tabular-nums transition ${
                paper.verification_passed
                  ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#166534] hover:bg-[#D1FAE5]"
                  : "border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]"
              }`}
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              {paper.verification_passed
                ? `✓ ${paper.verification_checks_count} 項校驗`
                : "檢視校驗"}
            </button>

            <a
              href={getPaperPdfUrl(paper.id, false)}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 rounded-md border border-[#D5D0C3] bg-[#FAF9F5] px-2.5 py-1 text-[11px] font-medium text-[#0F2942] hover:bg-[#F3F1EA]"
            >
              <Download className="h-3 w-3" />
              純試題 PDF
            </a>
            <a
              href={getPaperPdfUrl(paper.id, true)}
              target="_blank"
              rel="noopener noreferrer"
              className="hidden items-center gap-1 rounded-md border border-[#D5D0C3] bg-white px-2.5 py-1 text-[11px] font-medium text-[#525B65] hover:text-[#0F2942] sm:inline-flex"
            >
              <Download className="h-3 w-3" />
              含答案 PDF
            </a>
          </div>
        </div>
      </div>

      {/* Split-Pane Main Workspace */}
      <div className="mx-auto grid w-full max-w-[1600px] flex-1 grid-cols-1 gap-5 px-4 py-5 sm:px-6 lg:grid-cols-12">
        {/* LEFT PANE: Reference & Knowledge */}
        <section className="flex flex-col overflow-hidden rounded-lg border border-[#E6E3DA] bg-white shadow-[0_1px_2px_rgba(15,41,66,0.03)] lg:col-span-6 lg:h-[calc(100vh-148px)]">
          {/* Left Pane Tabs */}
          <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-[#E6E3DA] bg-[#FAF9F5] px-4 py-2">
            <div className="flex flex-wrap items-center gap-1">
              <button
                type="button"
                onClick={() => setLeftTab("materials")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                  leftTab === "materials"
                    ? "bg-[#0F2942] text-white"
                    : "text-[#525B65] hover:bg-[#EDEAE1] hover:text-[#0F2942]"
                }`}
              >
                <BookOpen className="h-3.5 w-3.5" />
                試題與材料
              </button>
              <button
                type="button"
                onClick={() => setLeftTab("scaffold")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                  leftTab === "scaffold"
                    ? "bg-[#0F2942] text-white"
                    : "text-[#525B65] hover:bg-[#EDEAE1] hover:text-[#0F2942]"
                }`}
              >
                <Compass className="h-3.5 w-3.5" />
                EO 框架提示
              </button>
              <button
                type="button"
                onClick={() => setLeftTab("answers")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                  leftTab === "answers"
                    ? "bg-[#0F2942] text-white"
                    : "text-[#525B65] hover:bg-[#EDEAE1] hover:text-[#0F2942]"
                }`}
              >
                <Sparkles className="h-3.5 w-3.5" />
                參考答案與陷阱解析
              </button>
              <button
                type="button"
                onClick={() => setLeftTab("annotated")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                  leftTab === "annotated"
                    ? "bg-[#0F2942] text-white"
                    : "text-[#525B65] hover:bg-[#EDEAE1] hover:text-[#0F2942]"
                }`}
              >
                <PenLine className="h-3.5 w-3.5" />
                作答逐段標註
                {currentGrading && (
                  <span
                    className={`ml-0.5 rounded px-1.5 py-0.2 font-mono text-[10px] tabular-nums ${
                      leftTab === "annotated"
                        ? "bg-white/20 text-white"
                        : "bg-[#E6E3DA] text-[#0F2942]"
                    }`}
                  >
                    {currentGrading.report.paragraph_critiques.length}
                  </span>
                )}
              </button>
            </div>
          </div>

          {/* Left Pane Scrollable Body */}
          <div className="archival-scroll flex-1 overflow-y-auto p-5">
            {leftTab === "scaffold" ? (
              <FrameworkScaffoldPanel scaffold={currentScaffold} />
            ) : leftTab === "answers" ? (
              <AnswerKeyPanel
                answerKey={currentAnswerKey}
                plantedTraps={currentTraps}
                revealed={revealedAnswers[questionKey]}
                onToggleReveal={() =>
                  setRevealedAnswers((prev) => ({
                    ...prev,
                    [questionKey]: !prev[questionKey],
                  }))
                }
              />
            ) : leftTab === "annotated" ? (
              currentGrading ? (
                (() => {
                  const submittedText =
                    currentGrading.essayText || drafts[questionKey] || "";
                  const paragraphs = submittedText
                    .trim()
                    .split(/\n+/)
                    .map((p) => p.trim())
                    .filter(Boolean);
                  const critiqueMap = new Map(
                    currentGrading.report.paragraph_critiques.map((c) => [
                      c.paragraph_index,
                      c,
                    ])
                  );

                  return (
                    <div className="space-y-4">
                      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#E6E3DA] bg-[#FAF9F5] px-4 py-3">
                        <div>
                          <h2 className="font-editorial text-sm font-bold text-[#0F2942]">
                            已提交作答逐段標註（對照右側 AI 批改報告）
                          </h2>
                          <p className="mt-0.5 text-[11px] text-[#525B65]">
                            共 {paragraphs.length} 段 · 依逐段診斷標示論述強項與改進位置
                          </p>
                        </div>
                        <div className="flex flex-wrap items-center gap-1.5 text-[10px] font-semibold">
                          <span className="rounded-sm border border-[#A7F3D0] bg-[#ECFDF5] px-2 py-0.5 text-[#166534]">
                            論述扎實
                          </span>
                          <span className="rounded-sm border border-[#FDE68A] bg-[#FFFBEB] px-2 py-0.5 text-[#B45309]">
                            可再深化
                          </span>
                          <span className="rounded-sm border border-[#FECACA] bg-[#FEF2F2] px-2 py-0.5 text-[#B91C1C]">
                            關鍵缺漏／偏誤
                          </span>
                        </div>
                      </div>

                      {paragraphs.length === 0 ? (
                        <div className="rounded-md border border-dashed border-[#D5D0C3] bg-[#FAF9F5] p-6 text-center text-xs text-[#78808A]">
                          暫無可標註的已提交作答段落。
                        </div>
                      ) : (
                        <div className="space-y-3">
                          {paragraphs.map((paragraph, idx) => {
                            const critique = critiqueMap.get(idx);
                            const style = critique
                              ? getRatingStyle(critique.rating)
                              : null;
                            return (
                              <article
                                key={`ann-p-${idx}`}
                                className={`rounded-md border border-[#E6E3DA] border-l-4 ${
                                  style ? style.borderClass : "border-l-[#D5D0C3]"
                                } bg-white p-4 shadow-[0_1px_2px_rgba(15,41,66,0.03)]`}
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="font-mono text-xs font-bold text-[#0F2942] tabular-nums">
                                    第 {idx + 1} 段
                                  </span>
                                  {style ? (
                                    <span
                                      className={`rounded-sm border px-2 py-0.5 text-[11px] font-semibold ${style.badgeClass}`}
                                    >
                                      {style.labelZh}
                                    </span>
                                  ) : (
                                    <span className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] px-2 py-0.5 text-[11px] text-[#78808A]">
                                      未單獨標註
                                    </span>
                                  )}
                                </div>
                                <p className="mt-2 whitespace-pre-line text-sm leading-7 text-[#1C232B]">
                                  {paragraph}
                                </p>
                                {critique && (
                                  <div className="mt-3 rounded border border-[#EDEAE1] bg-[#FAF9F5] px-3 py-2 text-xs leading-relaxed text-[#525B65]">
                                    <span className="font-semibold text-[#0F2942]">
                                      標註重點：
                                    </span>
                                    {critique.diagnosis}
                                  </div>
                                )}
                              </article>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  );
                })()
              ) : (
                <div className="flex h-full flex-col items-center justify-center py-12 text-center">
                  <PenLine className="h-9 w-9 text-[#B8B2A3]" />
                  <h3 className="mt-3 font-editorial text-base font-bold text-[#0F2942]">
                    尚未有本題的作答逐段標註
                  </h3>
                  <p className="mt-1 max-w-sm text-xs leading-relaxed text-[#525B65]">
                    提交右側作答進行 AI 逐段批改後，系統會自動在此以綠、琥珀、紅三色左框標註你已提交的完整段落，方便對照改寫。
                  </p>
                  <button
                    type="button"
                    onClick={() => setLeftTab("materials")}
                    className="mt-4 rounded-md bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163B5E]"
                  >
                    返回試題與材料
                  </button>
                </div>
              )
            ) : questionKey === "cn" ? (
              /* CHINESE POLICY QUESTION (Q1) */
              <div className="space-y-5">
                {/* Exam Instructions */}
                {paper.paper_json.exam_instructions_zh.length > 0 && (
                  <div className="rounded-md border border-[#E6E3DA] bg-[#FAF9F5] px-4 py-3 text-xs text-[#525B65]">
                    <div className="font-semibold text-[#0F2942]">應考須知</div>
                    <ul className="mt-1 list-disc space-y-0.5 pl-4">
                      {paper.paper_json.exam_instructions_zh.map((inst, i) => (
                        <li key={`inst-${i}`}>{inst}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Question Title & Context Header */}
                <div className="border-b border-[#E6E3DA] pb-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-sm bg-[#0F2942] px-2 py-0.5 font-mono text-[11px] font-bold text-white">
                      QUESTION {cnQ.question_number} · 中文政策論述
                    </span>
                    <TensionBadge tensionId={cnQ.tension_archetype} />
                    <span className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] px-2 py-0.5 text-[11px] text-[#525B65] tabular-nums">
                      資料時點：{cnQ.as_of_date}
                    </span>
                  </div>
                  <h1 className="mt-2.5 font-editorial text-xl font-bold leading-snug text-[#0F2942]">
                    {cnQ.title}
                  </h1>
                  <p className="mt-1.5 text-xs text-[#525B65]">
                    <strong className="text-[#0F2942]">指定身份：</strong>
                    {cnQ.role}
                  </p>
                </div>

                {/* Real Policy Background */}
                <section className="space-y-3">
                  <h2 className="font-editorial text-sm font-bold text-[#0F2942]">
                    一、真實香港政策背景
                  </h2>
                  <p className="whitespace-pre-line text-sm leading-7 text-[#1C232B]">
                    {cnQ.real_policy_background}
                  </p>

                  {cnQ.real_facts_table && (
                    <StructuredTableView table={cnQ.real_facts_table} />
                  )}

                  {cnQ.real_sources.length > 0 && (
                    <div className="rounded-md border border-[#E6E3DA] bg-[#FAF9F5] p-3">
                      <div className="text-[11px] font-semibold text-[#525B65]">
                        背景資料出處 ({cnQ.real_sources.length})
                      </div>
                      <ul className="mt-1.5 space-y-1 text-xs">
                        {cnQ.real_sources.map((src, i) => {
                          const safeHref = safeExternalUrl(src.url);
                          return (
                            <li
                              key={`cnsrc-${i}`}
                              className="flex flex-wrap items-center justify-between gap-2"
                            >
                              {safeHref ? (
                                <a
                                  href={safeHref}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-flex items-center gap-1 text-[#0F2942] hover:underline"
                                >
                                  <span>{src.title}</span>
                                  <ExternalLink className="h-3 w-3 opacity-70" />
                                </a>
                              ) : (
                                <span className="text-[#1C232B]">{src.title}</span>
                              )}
                              <span className="text-[11px] text-[#78808A] tabular-nums">
                                {src.publisher}
                                {src.published_date ? ` · ${src.published_date}` : ""}
                              </span>
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  )}
                </section>

                {/* Fictional Disclaimer + Tables */}
                <section className="space-y-3">
                  <div className="flex items-start gap-2.5 rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-3.5 py-2.5 text-xs text-[#92400E]">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#B45309]" />
                    <span>{cnQ.fictional_disclaimer}</span>
                  </div>

                  {cnQ.fictional_tables.map((tbl) => (
                    <StructuredTableView key={tbl.table_id} table={tbl} />
                  ))}
                </section>

                {/* Scope Notes (口徑提示) */}
                {cnQ.scope_notes && (
                  <section className="rounded-md border border-[#C5D5E6] border-l-4 border-l-[#0F2942] bg-[#EAF0F6]/55 p-4 text-xs">
                    <div className="font-bold text-[#0F2942]">
                      口徑提示（Scope & Denominator Notes）
                    </div>
                    <p className="mt-1 whitespace-pre-line leading-relaxed text-[#1C232B]">
                      {cnQ.scope_notes}
                    </p>
                  </section>
                )}

                {/* Proposal Summary & Sub-Tasks */}
                <section className="rounded-md border border-[#0F2942]/25 bg-[#FAF9F5] p-4">
                  <h2 className="font-editorial text-sm font-bold text-[#0F2942]">
                    二、擬議政策與寫作要求
                  </h2>
                  <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-[#1C232B]">
                    {cnQ.proposal_summary}
                  </p>
                  <div className="mt-3 space-y-2 border-t border-[#E6E3DA] pt-3">
                    {cnQ.sub_tasks.map((task, idx) => {
                      const cleanTask = task.replace(/^\([a-zA-Z0-9]+\)\s*/, "");
                      return (
                        <div
                          key={`subtask-${idx}`}
                          className="flex items-start gap-2 text-sm leading-relaxed text-[#0F2942]"
                        >
                          <span className="font-mono text-xs font-bold">
                            ({String.fromCharCode(97 + idx)})
                          </span>
                          <span className="font-medium">{cleanTask}</span>
                        </div>
                      );
                    })}
                  </div>
                </section>
              </div>
            ) : (
              /* ENGLISH CASE QUESTION (Q2) */
              <div className="space-y-5">
                <div className="border-b border-[#E6E3DA] pb-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-sm bg-[#0F2942] px-2 py-0.5 font-mono text-[11px] font-bold text-white">
                      QUESTION {enQ.question_number} · ENGLISH CASE ANALYSIS
                    </span>
                    <TensionBadge tensionId={enQ.tension_archetype} />
                    <span className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] px-2 py-0.5 text-[11px] text-[#525B65] tabular-nums">
                      As of {enQ.as_of_date}
                    </span>
                  </div>
                  <h1 className="mt-2.5 font-editorial text-xl font-bold leading-snug text-[#0F2942]">
                    {enQ.title}
                  </h1>
                  <p className="mt-1 text-xs text-[#525B65]">
                    <strong>Context:</strong> {enQ.city_or_bureau_context}
                  </p>
                </div>

                {/* Scenario & Task Card */}
                <section className="rounded-md border border-[#0F2942]/25 bg-[#FAF9F5] p-4 space-y-3">
                  <div>
                    <h2 className="font-editorial text-xs font-bold uppercase tracking-wider text-[#0F2942]">
                      Scenario
                    </h2>
                    <p className="mt-1 whitespace-pre-line text-sm leading-relaxed text-[#1C232B]">
                      {enQ.scenario}
                    </p>
                  </div>
                  <div className="border-t border-[#E6E3DA] pt-3">
                    <h2 className="font-editorial text-xs font-bold uppercase tracking-wider text-[#0F2942]">
                      Your Task
                    </h2>
                    <p className="mt-1 whitespace-pre-line text-sm font-medium leading-relaxed text-[#0F2942]">
                      {enQ.task}
                    </p>
                  </div>
                </section>

                {/* Multi-Tab Data File Switcher */}
                {enQ.data_files.length > 0 && (
                  <section className="space-y-3">
                    <div className="flex flex-wrap items-center gap-1.5 border-b border-[#E6E3DA] pb-2">
                      <span className="mr-1 inline-flex items-center gap-1 text-xs font-semibold text-[#525B65]">
                        <FileSpreadsheet className="h-3.5 w-3.5" />
                        Data Files:
                      </span>
                      {enQ.data_files.map((df, idx) => (
                        <button
                          key={`${df.file_label}-${idx}`}
                          type="button"
                          onClick={() => setActiveFileIndex(idx)}
                          className={`rounded-md border px-3 py-1 text-xs font-semibold transition ${
                            activeFileIndex === idx
                              ? "border-[#0F2942] bg-[#0F2942] text-white"
                              : "border-[#D5D0C3] bg-[#FAF9F5] text-[#525B65] hover:text-[#0F2942]"
                          }`}
                        >
                          {df.file_label}
                        </button>
                      ))}
                    </div>

                    {(() => {
                      const activeFile =
                        enQ.data_files[activeFileIndex] ?? enQ.data_files[0];
                      return (
                        <div className="rounded-md border border-[#E6E3DA] bg-white p-4 space-y-4">
                          <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[#F0EDE5] pb-3">
                            <div>
                              <span className="font-mono text-[11px] font-bold uppercase text-[#78808A]">
                                {activeFile.file_label}
                              </span>
                              <h3 className="font-editorial text-base font-bold text-[#0F2942]">
                                {activeFile.title}
                              </h3>
                            </div>
                            <span
                              className={`rounded-sm border px-2 py-0.5 text-[11px] font-medium ${
                                activeFile.is_fictional
                                  ? "border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]"
                                  : "border-[#BBF7D0] bg-[#ECFDF5] text-[#166534]"
                              }`}
                            >
                              {activeFile.is_fictional
                                ? "Fictional Exercise File"
                                : "Official Reference"}
                            </span>
                          </div>

                          <div className="space-y-3 text-sm leading-7 text-[#1C232B]">
                            {activeFile.content_paragraphs.map((p, idx) => (
                              <p key={`df-p-${idx}`} className="whitespace-pre-line">
                                {p}
                              </p>
                            ))}
                          </div>

                          {activeFile.tables.length > 0 && (
                            <div className="space-y-3 pt-1">
                              {activeFile.tables.map((tbl) => (
                                <StructuredTableView
                                  key={tbl.table_id}
                                  table={tbl}
                                />
                              ))}
                            </div>
                          )}
                        </div>
                      );
                    })()}
                  </section>
                )}

                {/* English Real Sources */}
                {enQ.real_sources.length > 0 && (
                  <div className="rounded-md border border-[#E6E3DA] bg-[#FAF9F5] p-3">
                    <div className="text-[11px] font-semibold text-[#525B65]">
                      Policy Context References ({enQ.real_sources.length})
                    </div>
                    <ul className="mt-1.5 space-y-1 text-xs">
                      {enQ.real_sources.map((src, i) => {
                        const safeHref = safeExternalUrl(src.url);
                        return (
                          <li
                            key={`ensrc-${i}`}
                            className="flex flex-wrap items-center justify-between gap-2"
                          >
                            {safeHref ? (
                              <a
                                href={safeHref}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-[#0F2942] hover:underline"
                              >
                                <span>{src.title}</span>
                                <ExternalLink className="h-3 w-3 opacity-70" />
                              </a>
                            ) : (
                              <span>{src.title}</span>
                            )}
                            <span className="text-[11px] text-[#78808A]">
                              {src.publisher}
                              {src.published_date ? ` · ${src.published_date}` : ""}
                            </span>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        </section>

        {/* RIGHT PANE: Writing Desk & AI Critique */}
        <section className="flex flex-col overflow-hidden rounded-lg border border-[#E6E3DA] bg-white shadow-[0_1px_2px_rgba(15,41,66,0.03)] lg:col-span-6 lg:h-[calc(100vh-148px)]">
          {/* Right Pane Tabs */}
          <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-[#E6E3DA] bg-[#FAF9F5] px-4 py-2">
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setRightTab("write")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                  rightTab === "write"
                    ? "bg-[#0F2942] text-white"
                    : "text-[#525B65] hover:bg-[#EDEAE1] hover:text-[#0F2942]"
                }`}
              >
                <PenTool className="h-3.5 w-3.5" />
                寫作答題 ({questionKey === "cn" ? "Q1 中文" : "Q2 EN"})
              </button>
              <button
                type="button"
                onClick={() => setRightTab("critique")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                  rightTab === "critique"
                    ? "bg-[#0F2942] text-white"
                    : "text-[#525B65] hover:bg-[#EDEAE1] hover:text-[#0F2942]"
                }`}
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                逐段 AI 批改報告
                {currentGrading && (
                  <span className="ml-1 rounded bg-white/20 px-1.5 py-0.2 font-mono text-[10px] tabular-nums">
                    {Math.round(currentGrading.report.overall_score)}分
                  </span>
                )}
              </button>
            </div>

            {/* Live Counters */}
            <div className="flex flex-wrap items-center gap-2 text-xs tabular-nums">
              {questionKey === "cn" ? (
                <>
                  <span className="rounded bg-white px-2 py-0.5 font-semibold text-[#0F2942] border border-[#E6E3DA]">
                    {cnMetrics.charCount} 字
                  </span>
                  <span className="rounded bg-[#FAF9F5] px-2 py-0.5 text-[#525B65] border border-[#E6E3DA]">
                    約 {cnMetrics.formattedPages} 頁（300字原稿紙）
                  </span>
                </>
              ) : (
                <>
                  <span className="rounded bg-white px-2 py-0.5 font-semibold text-[#0F2942] border border-[#E6E3DA]">
                    {enMetrics.wordCount} words
                  </span>
                  <span
                    className={`rounded border px-2 py-0.5 font-medium ${
                      enMetrics.isSentenceTooLong
                        ? "border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]"
                        : "border-[#BBF7D0] bg-[#ECFDF5] text-[#166534]"
                    }`}
                    title="Civil-service prose guardrail: keep average sentence length concise (<= 22 words)"
                  >
                    avg {enMetrics.avgSentenceLength} words/sentence
                    {enMetrics.isSentenceTooLong ? " (偏長)" : ""}
                  </span>
                </>
              )}
            </div>
          </div>

          {/* Right Pane Body */}
          {rightTab === "write" ? (
            <div className="flex flex-1 flex-col overflow-hidden">
              {!canGradeDirectly && (
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#FDE68A] bg-[#FFFBEB] px-4 py-2 text-xs text-[#92400E]">
                  <span>
                    {authenticated
                      ? "今日伺服器批改配額已用完，可設定臨時 BYOK 金鑰繼續批改。"
                      : "訪客可自由起草與離線儲存；提交 AI 批改請登入帳號或啟用臨時 BYOK 金鑰。"}
                  </span>
                  <div className="flex items-center gap-2">
                    {!authenticated && (
                      <Link
                        href="/login"
                        className="font-semibold text-[#0F2942] underline"
                      >
                        登入
                      </Link>
                    )}
                    <button
                      type="button"
                      onClick={() => setByokModalOpen(true)}
                      className="inline-flex items-center gap-1 rounded border border-[#D5D0C3] bg-white px-2 py-0.5 text-[11px] font-semibold text-[#0F2942]"
                    >
                      <KeyRound className="h-3 w-3" />
                      設定 BYOK
                    </button>
                  </div>
                </div>
              )}

              <textarea
                value={currentText}
                onChange={(e) => handleTextChange(e.target.value)}
                placeholder={
                  questionKey === "cn"
                    ? "請在此撰寫中文政策論述（建議分段：一、界定問題與數據口徑；二、立場與核心理據；三、回應最強反方與數據陷阱；四、具法定權限與執行條件之建議；五、結論）..."
                    : "Draft your English Case Analysis memo/report here (recommended: Executive Summary & Clear Stance, Critical Data Verification & Denominator/Timing Analysis, Stakeholder Trade-offs & Counter-arguments, Statutory & Operational Recommendations, Implementation Timeline)..."
                }
                className="archival-scroll min-h-[380px] flex-1 resize-none border-0 bg-white p-5 text-sm leading-7 text-[#1C232B] placeholder:text-[#9AA0A8] focus:outline-none"
              />

              {actionError && (
                <div className="mx-4 mb-2 flex items-start gap-2 rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2 text-xs text-[#B91C1C]">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{actionError}</span>
                </div>
              )}

              {/* Bottom Action Footer */}
              <div className="flex flex-wrap items-center justify-between gap-2.5 border-t border-[#E6E3DA] bg-[#FAF9F5] px-4 py-3">
                <div className="text-[11px] text-[#78808A]">
                  {saveFeedback ? (
                    <span className="font-medium text-[#166534]">
                      ✓ {saveFeedback}
                    </span>
                  ) : authenticated ? (
                    <span>草稿已即時本地備份，停止輸入約 3.5 秒自動同步雲端</span>
                  ) : (
                    <span>訪客草稿已自動暫存於瀏覽器本地</span>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={savingDraft}
                    onClick={() => void handleSaveDraft()}
                    className="inline-flex items-center gap-1.5 rounded-md border border-[#D5D0C3] bg-white px-3 py-2 text-xs font-medium text-[#0F2942] hover:bg-[#F3F1EA] disabled:opacity-50"
                  >
                    {savingDraft ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Save className="h-3.5 w-3.5" />
                    )}
                    儲存草稿
                  </button>
                  <button
                    type="button"
                    disabled={gradingLoading}
                    onClick={() => void handleGrade()}
                    className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#163B5E] disabled:opacity-50"
                  >
                    {gradingLoading ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Send className="h-3.5 w-3.5" />
                    )}
                    {gradingLoading ? "正在進行 AI 逐段批改..." : "提交 AI 逐段批改"}
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="archival-scroll flex-1 overflow-y-auto p-5">
              {currentGrading ? (
                <CritiqueReportPanel
                  report={currentGrading.report}
                  persisted={currentGrading.persisted}
                />
              ) : (
                <div className="flex h-full flex-col items-center justify-center py-12 text-center">
                  <Sparkles className="h-9 w-9 text-[#B8B2A3]" />
                  <h3 className="mt-3 font-editorial text-base font-bold text-[#0F2942]">
                    尚未有本題的 AI 批改報告
                  </h3>
                  <p className="mt-1 max-w-sm text-xs leading-relaxed text-[#525B65]">
                    請先在「寫作答題」分頁撰寫你的論述，再點擊「提交 AI 逐段批改」，系統將按六大政策嚴謹度維度、EO 公文護欄與預設陷阱為你逐段紅筆點評。
                  </p>
                  <button
                    type="button"
                    onClick={() => setRightTab("write")}
                    className="mt-4 rounded-md bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163B5E]"
                  >
                    返回寫作答題
                  </button>
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      <VerificationModal
        open={verifyModalOpen}
        onClose={() => setVerifyModalOpen(false)}
        paperCode={paper.paper_code}
        report={paper.verification_report_json}
      />
    </div>
  );
}

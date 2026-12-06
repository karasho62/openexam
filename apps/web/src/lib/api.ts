/**
 * Single typed OpenExam API client.
 * - Uses NEXT_PUBLIC_API_BASE_URL (default http://localhost:8000)
 * - Always sends credentials: "include" for HttpOnly cookie sessions
 * - Automatically attaches session-only BYOK headers (X-OpenExam-BYOK-*) when enabled
 */

import type {
  AttemptOut,
  AttemptsListResponse,
  AuthMeResponse,
  AuthUserResponse,
  BYOKConfig,
  CrawlRunResponse,
  DailyPipelineRunResponse,
  DashboardStatsResponse,
  DifficultyMode,
  ExamPackInfo,
  ExamPaperDetail,
  GeneratePaperRequest,
  GeneratePaperResponse,
  GradeResponse,
  HealthResponse,
  LLMProviderOut,
  LLMProviderTestResponse,
  LLMRoutingOut,
  LLMStage,
  LLMUsageResponse,
  NewsSourceOut,
  PaperListResponse,
  PipelineJobOut,
  ProviderType,
  QuestionKey,
  RadarArticlesResponse,
  RadarClustersResponse,
  SchedulerSettingsOut,
  UserRole,
  UserSummary,
} from "./types";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

const BYOK_STORAGE_KEY = "openexam_byok_session_v1";

export class ApiError extends Error {
  status: number;
  detail: string;
  data?: unknown;

  constructor(status: number, detail: string, data?: unknown) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.data = data;
  }
}

let inMemoryByok: BYOKConfig | null = null;

export function loadByokConfig(): BYOKConfig | null {
  if (inMemoryByok) return inMemoryByok;
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(BYOK_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as BYOKConfig;
    inMemoryByok = parsed;
    return parsed;
  } catch {
    return null;
  }
}

export function saveByokConfig(config: BYOKConfig | null): void {
  inMemoryByok = config;
  if (typeof window === "undefined") return;
  try {
    if (
      !config ||
      !config.enabled ||
      (config.provider !== "mock" && !config.apiKey.trim())
    ) {
      window.sessionStorage.removeItem(BYOK_STORAGE_KEY);
    } else {
      window.sessionStorage.setItem(BYOK_STORAGE_KEY, JSON.stringify(config));
    }
  } catch {
    // Ignore sessionStorage restrictions in private contexts; memory still holds config
  }
}

export function getByokHeaders(): Record<string, string> {
  const cfg = loadByokConfig();
  if (!cfg || !cfg.enabled) return {};
  if (cfg.provider !== "mock" && !cfg.apiKey.trim()) return {};

  const headers: Record<string, string> = {
    "X-OpenExam-BYOK-Provider": cfg.provider,
    "X-OpenExam-BYOK-Model": cfg.model.trim() || "gpt-4o",
    "X-OpenExam-BYOK-Key": cfg.apiKey.trim() || "mock-key",
  };
  if (cfg.baseUrl?.trim()) {
    headers["X-OpenExam-BYOK-Base-URL"] = cfg.baseUrl.trim();
  }
  return headers;
}

interface FetchOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  includeByok?: boolean;
}

let activeRefreshPromise: Promise<boolean> | null = null;

async function tryRefreshAuthToken(): Promise<boolean> {
  if (activeRefreshPromise) {
    return activeRefreshPromise;
  }
  activeRefreshPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { Accept: "application/json" },
        credentials: "include",
      });
      return res.status === 200;
    } catch {
      return false;
    } finally {
      activeRefreshPromise = null;
    }
  })();
  return activeRefreshPromise;
}

async function apiFetch<T>(
  path: string,
  options: FetchOptions = {},
  allowTokenRefresh = true
): Promise<T> {
  const { body, includeByok = false, headers: customHeaders, ...rest } = options;

  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
    ...(includeByok ? getByokHeaders() : {}),
    ...(customHeaders as Record<string, string> | undefined),
  };

  const hasByokHeaders = Object.keys(headers).some((key) =>
    key.toLowerCase().startsWith("x-openexam-byok-")
  );

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...rest,
      headers,
      credentials: "include",
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(
      0,
      `無法連接 OpenExam 後端服務 (${API_BASE_URL})，請確認 API 伺服器已啟動。`
    );
  }

  if (
    response.status === 401 &&
    allowTokenRefresh &&
    !path.startsWith("/api/v1/auth/") &&
    !hasByokHeaders
  ) {
    const refreshed = await tryRefreshAuthToken();
    if (refreshed) {
      return apiFetch<T>(path, options, false);
    }
  }

  if (response.status === 204) {
    return undefined as T;
  }

  let data: unknown = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  } else {
    const text = await response.text().catch(() => "");
    data = text;
  }

  if (!response.ok) {
    let detail = `請求失敗 (HTTP ${response.status})`;
    if (data && typeof data === "object" && "detail" in data) {
      const d = (data as { detail: unknown }).detail;
      if (typeof d === "string") {
        detail = d;
      } else if (Array.isArray(d)) {
        detail = d
          .map((item) =>
            typeof item === "object" && item && "msg" in item
              ? String((item as { msg: unknown }).msg)
              : String(item)
          )
          .join("; ");
      }
    } else if (typeof data === "string" && data.trim()) {
      detail = data.trim().slice(0, 240);
    }
    throw new ApiError(response.status, detail, data);
  }

  return data as T;
}

export function getPaperPdfUrl(paperId: number, includeAnswers = false): string {
  return `${API_BASE_URL}/api/v1/papers/${paperId}/pdf?include_answers=${includeAnswers ? "true" : "false"}`;
}

export const api = {
  // ---- Health & Packs ----
  getHealth: () => apiFetch<HealthResponse>("/api/v1/health"),
  getPacks: () => apiFetch<ExamPackInfo[]>("/api/v1/packs"),

  // ---- Auth ----
  getMe: () => apiFetch<AuthMeResponse>("/api/v1/auth/me"),
  login: (payload: { email: string; password: string }) =>
    apiFetch<AuthUserResponse>("/api/v1/auth/login", {
      method: "POST",
      body: payload,
    }),
  register: (payload: {
    email: string;
    password: string;
    display_name: string;
  }) =>
    apiFetch<AuthUserResponse>("/api/v1/auth/register", {
      method: "POST",
      body: payload,
    }),
  logout: () =>
    apiFetch<{ ok: boolean }>("/api/v1/auth/logout", {
      method: "POST",
    }),

  // ---- Daily HK Policy Radar ----
  getRadarClusters: (params?: {
    pack_id?: string;
    date?: string;
    tension?: string;
    limit?: number;
  }) => {
    const sp = new URLSearchParams();
    sp.set("pack_id", params?.pack_id || "hk-jre");
    if (params?.date) sp.set("date", params.date);
    if (params?.tension) sp.set("tension", params.tension);
    if (params?.limit) sp.set("limit", String(params.limit));
    return apiFetch<RadarClustersResponse>(`/api/v1/radar/clusters?${sp.toString()}`);
  },
  getRadarArticles: (params?: { pack_id?: string; limit?: number }) => {
    const sp = new URLSearchParams();
    sp.set("pack_id", params?.pack_id || "hk-jre");
    if (params?.limit) sp.set("limit", String(params.limit));
    return apiFetch<RadarArticlesResponse>(`/api/v1/radar/articles?${sp.toString()}`);
  },

  // ---- Exam Papers ----
  listPapers: (params?: {
    pack_id?: string;
    mode?: string;
    tension?: string;
    q?: string;
    limit?: number;
    offset?: number;
  }) => {
    const sp = new URLSearchParams();
    sp.set("pack_id", params?.pack_id || "hk-jre");
    if (params?.mode) sp.set("mode", params.mode);
    if (params?.tension) sp.set("tension", params.tension);
    if (params?.q) sp.set("q", params.q);
    if (params?.limit !== undefined) sp.set("limit", String(params.limit));
    if (params?.offset !== undefined) sp.set("offset", String(params.offset));
    return apiFetch<PaperListResponse>(`/api/v1/papers?${sp.toString()}`);
  },
  getPaper: (paperId: number | string) =>
    apiFetch<ExamPaperDetail>(`/api/v1/papers/${paperId}`),
  generatePaper: (payload: GeneratePaperRequest) =>
    apiFetch<GeneratePaperResponse>("/api/v1/papers/generate", {
      method: "POST",
      body: payload,
      includeByok: true,
    }),

  // ---- Attempts, Grading & Dashboard ----
  listAttempts: (paperId?: number) => {
    const q = paperId ? `?paper_id=${paperId}` : "";
    return apiFetch<AttemptsListResponse>(`/api/v1/attempts${q}`);
  },
  saveDraft: (payload: {
    paper_id: number;
    question_key: QuestionKey;
    draft_text: string;
    elapsed_seconds: number;
  }) =>
    apiFetch<AttemptOut>("/api/v1/attempts/draft", {
      method: "POST",
      body: payload,
    }),
  gradeEssay: (payload: {
    paper_id: number;
    question_key: QuestionKey;
    essay_text: string;
    elapsed_seconds: number;
    attempt_id?: number;
  }) =>
    apiFetch<GradeResponse>("/api/v1/attempts/grade", {
      method: "POST",
      body: payload,
      includeByok: true,
    }),
  getDashboardStats: () =>
    apiFetch<DashboardStatsResponse>("/api/v1/dashboard/stats"),

  // ---- Admin: News Sources & Crawl ----
  adminListSources: (packId = "hk-jre") =>
    apiFetch<{ items: NewsSourceOut[] }>(
      `/api/v1/admin/sources?pack_id=${encodeURIComponent(packId)}`
    ),
  adminCreateSource: (payload: {
    pack_id: string;
    name: string;
    url: string;
    source_type: string;
    language: string;
    category: string;
    is_enabled: boolean;
  }) =>
    apiFetch<NewsSourceOut>("/api/v1/admin/sources", {
      method: "POST",
      body: payload,
    }),
  adminUpdateSource: (
    id: number,
    payload: {
      name?: string;
      url?: string;
      is_enabled?: boolean;
      category?: string;
    }
  ) =>
    apiFetch<NewsSourceOut>(`/api/v1/admin/sources/${id}`, {
      method: "PATCH",
      body: payload,
    }),
  adminDeleteSource: (id: number) =>
    apiFetch<void>(`/api/v1/admin/sources/${id}`, {
      method: "DELETE",
    }),
  adminRunCrawl: (payload: { pack_id: string; cluster: boolean }) =>
    apiFetch<CrawlRunResponse>("/api/v1/admin/crawl/run", {
      method: "POST",
      body: payload,
    }),

  // ---- Admin: Scheduler & Jobs ----
  adminGetScheduler: (packId = "hk-jre") =>
    apiFetch<SchedulerSettingsOut>(
      `/api/v1/admin/scheduler?pack_id=${encodeURIComponent(packId)}`
    ),
  adminUpdateScheduler: (payload: {
    pack_id: string;
    enabled: boolean;
    cron_expr: string;
    timezone: string;
    daily_paper_count: number;
    default_mode: DifficultyMode;
  }) =>
    apiFetch<SchedulerSettingsOut>("/api/v1/admin/scheduler", {
      method: "PUT",
      body: payload,
    }),
  adminRunDailyPipeline: (payload: {
    pack_id: string;
    paper_count?: number;
    difficulty_mode?: DifficultyMode;
    run_crawl?: boolean;
  }) =>
    apiFetch<DailyPipelineRunResponse>("/api/v1/admin/pipeline/run-daily", {
      method: "POST",
      body: payload,
    }),
  adminListJobs: (limit = 30) =>
    apiFetch<{ items: PipelineJobOut[] }>(`/api/v1/admin/jobs?limit=${limit}`),

  // ---- Admin: LLM Providers, Routing & Usage ----
  adminListProviders: () =>
    apiFetch<{ items: LLMProviderOut[] }>("/api/v1/admin/llm/providers"),
  adminCreateProvider: (payload: {
    name: string;
    provider_type: ProviderType;
    base_url?: string | null;
    api_key?: string | null;
    models: string[];
    is_enabled: boolean;
  }) =>
    apiFetch<LLMProviderOut>("/api/v1/admin/llm/providers", {
      method: "POST",
      body: payload,
    }),
  adminUpdateProvider: (
    id: number,
    payload: {
      name?: string;
      provider_type?: ProviderType;
      base_url?: string | null;
      api_key?: string | null;
      models?: string[];
      is_enabled?: boolean;
    }
  ) =>
    apiFetch<LLMProviderOut>(`/api/v1/admin/llm/providers/${id}`, {
      method: "PATCH",
      body: payload,
    }),
  adminDeleteProvider: (id: number) =>
    apiFetch<void>(`/api/v1/admin/llm/providers/${id}`, {
      method: "DELETE",
    }),
  adminTestProvider: (id: number, modelName?: string) =>
    apiFetch<LLMProviderTestResponse>(`/api/v1/admin/llm/providers/${id}/test`, {
      method: "POST",
      body: modelName ? { model_name: modelName } : {},
    }),
  adminGetRouting: () =>
    apiFetch<{ items: LLMRoutingOut[] }>("/api/v1/admin/llm/routing"),
  adminUpdateRouting: (routes: {
    stage: LLMStage;
    provider_id: number;
    model_name: string;
    temperature: number;
    max_tokens: number;
  }[]) =>
    apiFetch<{ items: LLMRoutingOut[] }>("/api/v1/admin/llm/routing", {
      method: "PUT",
      body: { routes },
    }),
  adminGetUsage: (days = 30) =>
    apiFetch<LLMUsageResponse>(`/api/v1/admin/llm/usage?days=${days}`),

  // ---- Admin: Users & Quotas ----
  adminListUsers: () =>
    apiFetch<{ items: UserSummary[] }>("/api/v1/admin/users"),
  adminUpdateUser: (
    id: number,
    payload: {
      role?: UserRole;
      daily_grade_quota?: number;
      daily_gen_quota?: number;
      is_active?: boolean;
    }
  ) =>
    apiFetch<UserSummary>(`/api/v1/admin/users/${id}`, {
      method: "PATCH",
      body: payload,
    }),
};

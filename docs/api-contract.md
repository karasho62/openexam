# OpenExam REST API Contract (v1)

Base URL: `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`)
All JSON endpoints live under `/api/v1`.
Auth uses `HttpOnly` cookies (`openexam_access_token`, `openexam_refresh_token`) with `credentials: "include"`.

## Optional BYOK Headers (Never Persisted / Never Logged)
Requests to grading or generation endpoints may pass:
- `X-OpenExam-BYOK-Provider`: `openai` | `anthropic` | `gemini` | `openai_compatible` | `mock`
- `X-OpenExam-BYOK-Model`: e.g. `gpt-4o`, `claude-3-5-sonnet-latest`, `gemini-2.5-pro`, `deepseek-chat`
- `X-OpenExam-BYOK-Key`: plaintext user API key (memory-only for this request)
- `X-OpenExam-BYOK-Base-URL`: optional custom base URL (required for `openai_compatible`)

---

## 1. Health & Exam Packs
- `GET /api/v1/health` → `{ "status": "ok", "version": "0.1.0", "scheduler_running": bool, "active_packs": ["hk-jre"] }`
- `GET /api/v1/packs` → `[{ "pack_id", "name", "description", "version", "languages", "modes", "taxonomy": [{ "id", "name_zh", "name_en", "tension", "values" }] }]`

## 2. Auth & Profile (Multi-User + Guest-First)
- `POST /api/v1/auth/register` `{ email, password, display_name }` → `201` `{ user }` (sets cookies)
- `POST /api/v1/auth/login` `{ email, password }` → `200` `{ user }` (sets cookies)
- `POST /api/v1/auth/logout` → `200` `{ ok: true }` (clears cookies)
- `GET /api/v1/auth/me` → `200` `{ authenticated: bool, user: UserSummary | null, quota: { grade_used, grade_limit, gen_used, gen_limit } | null }`
  - `UserSummary`: `{ id, email, display_name, role: "user"|"admin", daily_grade_quota, daily_gen_quota, created_at }`

## 3. Daily HK Policy Radar (Public Read + Admin/User Trigger)
- `GET /api/v1/radar/clusters?pack_id=hk-jre&date=YYYY-MM-DD&tension=&limit=30`
  → `{ items: PolicyClusterOut[], total: int, available_dates: string[] }`
  - `PolicyClusterOut`: `{ id, pack_id, cluster_date, title_zh, title_en, tension_archetype, policy_summary, stakeholders: string[], score: int, status, source_articles: [{ id, title, url, source_name, published_at, language }] }`
- `GET /api/v1/radar/articles?pack_id=hk-jre&limit=50`
  → `{ items: NewsArticleOut[], total: int }`

## 4. Exam Papers & PDF Export (Public Read + Generate)
- `GET /api/v1/papers?pack_id=hk-jre&mode=&tension=&q=&limit=20&offset=0`
  → `{ items: ExamPaperSummary[], total: int }`
  - `ExamPaperSummary`: `{ id, pack_id, paper_code, title_zh, title_en, difficulty_mode, tension_archetypes: string[], source_cluster_id, verification_passed: bool, verification_checks_count: int, is_published, created_at }`
- `GET /api/v1/papers/{paper_id}`
  → `ExamPaperDetail` (`ExamPaperSummary` + `paper_json`, `answer_key_json`, `verification_report_json`, `source_cluster`)
- `GET /api/v1/papers/{paper_id}/pdf?include_answers=false|true`
  → `application/pdf` binary attachment (`Content-Disposition: attachment; filename="<paper_code>.pdf"`)
- `POST /api/v1/papers/generate`
  - Allowed for: `admin`, authenticated user within `daily_gen_quota`, OR guest/user supplying BYOK headers.
  - Body: `{ pack_id: "hk-jre", difficulty_mode: "realistic"|"foundation", cluster_id?: int, custom_topic?: string, custom_context?: string }`
  - Response: `201` `{ paper: ExamPaperDetail, job_id: int }`

## 5. Interactive Attempts, AI Paragraph Grading & Personal Dashboard
- `GET /api/v1/attempts?paper_id=` (authenticated) → `{ items: AttemptOut[] }`
- `POST /api/v1/attempts/draft` (authenticated)
  - Body: `{ paper_id: int, question_key: "cn"|"en", draft_text: string, elapsed_seconds: int }`
  - Response: `200` `AttemptOut`
- `POST /api/v1/attempts/grade`
  - Allowed for: authenticated user within `daily_grade_quota`, `admin`, OR guest/user with BYOK headers.
  - Body: `{ paper_id: int, question_key: "cn"|"en", essay_text: string, elapsed_seconds: int, attempt_id?: int }`
  - Response: `200` `{ attempt: AttemptOut | null, grading: JREGradingReport, persisted: bool }`
- `GET /api/v1/dashboard/stats` (authenticated)
  → `{ total_attempts, graded_attempts, average_score, dimension_averages: Record<string, number>, tension_breakdown: [{ tension, count, avg_score }], recent_attempts: AttemptOut[], weak_spots: string[], quota: { grade_used, grade_limit, gen_used, gen_limit } }`

## 6. RBAC Admin Console (All Require `role == "admin"`, else `401`/`403`)
- **News Sources**:
  - `GET /api/v1/admin/sources?pack_id=hk-jre` → `{ items: NewsSourceOut[] }`
  - `POST /api/v1/admin/sources` `{ pack_id, name, url, source_type, language, category, is_enabled }` → `201` `NewsSourceOut`
  - `PATCH /api/v1/admin/sources/{id}` `{ name?, url?, is_enabled?, category? }` → `200` `NewsSourceOut`
  - `DELETE /api/v1/admin/sources/{id}` → `204`
  - `POST /api/v1/admin/crawl/run` `{ pack_id: "hk-jre", cluster: true }` → `200` `{ job: PipelineJobOut, fetched_articles: int, created_clusters: int }`
- **Daily Scheduler & Batch Auto-Generation**:
  - `GET /api/v1/admin/scheduler?pack_id=hk-jre` → `SchedulerSettingsOut`
  - `PUT /api/v1/admin/scheduler` `{ pack_id, enabled, cron_expr, timezone, daily_paper_count, default_mode }` → `200` `SchedulerSettingsOut`
  - `POST /api/v1/admin/pipeline/run-daily` `{ pack_id: "hk-jre", paper_count?: int, difficulty_mode?: "realistic"|"foundation", run_crawl?: bool }` → `200` `{ job: PipelineJobOut, generated_papers: ExamPaperSummary[] }`
  - `GET /api/v1/admin/jobs?limit=30` → `{ items: PipelineJobOut[] }`
- **LLM Providers, Routing & Usage Ledger**:
  - `GET /api/v1/admin/llm/providers` → `{ items: LLMProviderOut[] }` (keys always masked!)
  - `POST /api/v1/admin/llm/providers` `{ name, provider_type, base_url?, api_key?, models: string[], is_enabled }` → `201` `LLMProviderOut`
  - `PATCH /api/v1/admin/llm/providers/{id}` → `200` `LLMProviderOut`
  - `DELETE /api/v1/admin/llm/providers/{id}` → `204`
  - `POST /api/v1/admin/llm/providers/{id}/test` `{ model_name? }` → `200` `{ ok: bool, latency_ms: int, message: string }`
  - `GET /api/v1/admin/llm/routing` → `{ items: LLMRoutingOut[] }`
  - `PUT /api/v1/admin/llm/routing` `{ routes: [{ stage, provider_id, model_name, temperature, max_tokens }] }` → `200` `{ items: LLMRoutingOut[] }`
  - `GET /api/v1/admin/llm/usage?days=30` → `{ total_calls, total_prompt_tokens, total_completion_tokens, total_cost_usd, by_stage: [...], recent_logs: [...] }`
- **Users & Quotas**:
  - `GET /api/v1/admin/users` → `{ items: UserSummary[] }`
  - `PATCH /api/v1/admin/users/{id}` `{ role?, daily_grade_quota?, daily_gen_quota?, is_active? }` → `200` `UserSummary`

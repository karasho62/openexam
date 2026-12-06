/**
 * Authoritative TypeScript contracts matching:
 * - docs/api-contract.md
 * - apps/api/app/packs/hk_jre/schemas.py
 * - apps/api/app/packs/base.py
 * - apps/api/app/db/models.py
 */

export type DifficultyMode = "realistic" | "foundation";
export type QuestionKey = "cn" | "en";
export type UserRole = "user" | "admin";
export type ProviderType =
  | "openai"
  | "anthropic"
  | "gemini"
  | "openai_compatible"
  | "mock";

export type LLMStage =
  | "fast_screen"
  | "blueprint"
  | "paper_draft"
  | "answer_key"
  | "grader";

export type TensionArchetypeId =
  | "welfare_distribution"
  | "economy_industry"
  | "regulation_freedom"
  | "resources_environment"
  | "social_consensus"
  | "tech_new_economy";

export type PlantedTrapType =
  | "denominator_mix"
  | "overlap_double_count"
  | "cashflow_timing"
  | "statutory_power"
  | "non_distinct_measures"
  | "non_representative_sample"
  | "incentive_distortion"
  | "scope_time_mismatch";

export type ParagraphRating = "strong" | "improvable" | "flaw";
export type TrapCheckStatus =
  | "handled"
  | "partially_handled"
  | "missed"
  | "fell_into_trap";

export type GradingBand =
  | "A (Strong Interview)"
  | "B (Pass / Competitive)"
  | "C (Borderline)"
  | "D (Below Pass)";

// ---- Health & Packs ----

export interface HealthResponse {
  status: string;
  version: string;
  scheduler_running: boolean;
  active_packs: string[];
}

export interface TaxonomyItem {
  id: string;
  name_zh: string;
  name_en: string;
  tension: string;
  values: string;
  common_pitfall?: string;
}

export interface ExamPackInfo {
  pack_id: string;
  name: string;
  description: string;
  version: string;
  languages: string[];
  modes: string[];
  taxonomy: TaxonomyItem[];
  default_duration_minutes?: number;
}

// ---- Auth & Quota ----

export interface UserSummary {
  id: number;
  email: string;
  display_name: string;
  role: UserRole;
  daily_grade_quota: number;
  daily_gen_quota: number;
  is_active?: boolean;
  created_at: string;
}

export interface QuotaSummary {
  grade_used: number;
  grade_limit: number;
  gen_used: number;
  gen_limit: number;
}

export interface AuthMeResponse {
  authenticated: boolean;
  user: UserSummary | null;
  quota: QuotaSummary | null;
}

export interface AuthUserResponse {
  user: UserSummary;
}

// ---- BYOK ----

export interface BYOKConfig {
  enabled: boolean;
  provider: ProviderType;
  model: string;
  apiKey: string;
  baseUrl?: string;
}

// ---- Radar (Sources, Articles, Clusters) ----

export interface ClusterSourceArticle {
  id: number;
  title: string;
  url: string;
  source_name: string;
  published_at: string | null;
  language: string;
}

export interface PolicyClusterOut {
  id: number;
  pack_id: string;
  cluster_date: string;
  title_zh: string;
  title_en: string;
  tension_archetype: string;
  policy_summary: string;
  stakeholders: string[];
  score: number;
  status: string;
  source_articles: ClusterSourceArticle[];
}

export interface RadarClustersResponse {
  items: PolicyClusterOut[];
  total: number;
  available_dates: string[];
}

export interface NewsArticleOut {
  id: number;
  pack_id?: string;
  source_id?: number | null;
  source_name?: string | null;
  url: string;
  title: string;
  summary: string;
  language: string;
  published_at: string | null;
  fetched_at: string;
}

export interface RadarArticlesResponse {
  items: NewsArticleOut[];
  total: number;
}

// ---- HK JRE Paper Schemas ----

export interface SourceAttribution {
  title: string;
  publisher: string;
  url: string;
  published_date: string;
}

export interface StructuredTable {
  table_id: string;
  title: string;
  is_fictional: boolean;
  unit_note: string;
  columns: string[];
  rows: (string | number)[][];
  sum_check_columns?: number[];
  total_row_index?: number | null;
  ratio_checks?: Record<string, number | string>[];
}

export interface MathAssertion {
  assertion_id: string;
  description: string;
  expression: string;
  expected: number;
  tolerance: number;
}

export interface PlantedTrap {
  trap_id: string;
  trap_type: PlantedTrapType;
  title: string;
  embedded_location: string;
  common_mistake: string;
  expected_insight: string;
}

export interface FrameworkScaffold {
  five_layer_outline: string[];
  pros_cons_dimensions: Record<string, string[]>;
  recommendation_toolkit: string[];
  public_consensus_note: string;
  useful_connectors: string[];
}

export interface ChinesePolicyQuestion {
  question_number: number;
  title: string;
  tension_archetype: string;
  as_of_date: string;
  real_policy_background: string;
  real_facts_table: StructuredTable | null;
  real_sources: SourceAttribution[];
  fictional_disclaimer: string;
  fictional_tables: StructuredTable[];
  scope_notes: string;
  role: string;
  proposal_summary: string;
  sub_tasks: string[];
  planted_traps: PlantedTrap[];
  math_assertions: MathAssertion[];
  framework_scaffold: FrameworkScaffold | null;
}

export interface EnglishDataFile {
  file_label: string;
  title: string;
  is_fictional: boolean;
  content_paragraphs: string[];
  tables: StructuredTable[];
}

export interface EnglishCaseQuestion {
  question_number: number;
  title: string;
  tension_archetype: string;
  as_of_date: string;
  city_or_bureau_context: string;
  scenario: string;
  task: string;
  data_files: EnglishDataFile[];
  real_sources: SourceAttribution[];
  planted_traps: PlantedTrap[];
  math_assertions: MathAssertion[];
  framework_scaffold: FrameworkScaffold | null;
}

export interface JREPaperPayload {
  pack_id: string;
  difficulty_mode: DifficultyMode;
  duration_minutes: number;
  exam_instructions_zh: string[];
  chinese_question: ChinesePolicyQuestion;
  english_question: EnglishCaseQuestion;
}

export interface MarkingAnalysisSection {
  heading: string;
  content: string;
}

export interface TrapResolution {
  trap_id: string;
  resolution: string;
}

export interface QuestionAnswerKey {
  recommended_stance_summary: string;
  non_unique_stance_note: string;
  model_essay_paragraphs: string[];
  alternative_stance_outline: string[];
  marking_analysis_sections: MarkingAnalysisSection[];
  trap_resolutions: TrapResolution[];
}

export interface JREAnswerKeyPayload {
  chinese_key: QuestionAnswerKey;
  english_key: QuestionAnswerKey;
}

export interface VerificationCheck {
  check_id: string;
  category: string;
  passed: boolean;
  message: string;
  details?: Record<string, unknown>;
}

export interface VerificationReport {
  passed: boolean;
  checks: VerificationCheck[];
  errors: string[];
  warnings: string[];
}

// ---- Exam Papers API ----

export interface ExamPaperSummary {
  id: number;
  pack_id: string;
  paper_code: string;
  title_zh: string;
  title_en: string;
  difficulty_mode: DifficultyMode;
  tension_archetypes: string[];
  source_cluster_id: number | null;
  verification_passed: boolean;
  verification_checks_count: number;
  is_published: boolean;
  created_at: string;
}

export interface ExamPaperDetail extends ExamPaperSummary {
  paper_json: JREPaperPayload;
  answer_key_json: JREAnswerKeyPayload;
  verification_report_json: VerificationReport;
  source_cluster: PolicyClusterOut | null;
}

export interface PaperListResponse {
  items: ExamPaperSummary[];
  total: number;
}

export interface GeneratePaperRequest {
  pack_id: string;
  difficulty_mode: DifficultyMode;
  cluster_id?: number;
  custom_topic?: string;
  custom_context?: string;
}

export interface GeneratePaperResponse {
  paper: ExamPaperDetail;
  job_id: number;
}

// ---- Attempts & Grading ----

export interface ParagraphCritique {
  paragraph_index: number;
  excerpt: string;
  rating: ParagraphRating;
  diagnosis: string;
  rewrite_suggestion: string;
}

export interface RubricDimensionScore {
  dimension_id: string;
  name: string;
  score: number;
  comment: string;
}

export interface EOStyleGuardrailCheck {
  check_name: string;
  passed: boolean;
  note: string;
}

export interface TrapCheckResult {
  trap_id: string;
  title: string;
  status: TrapCheckStatus;
  evidence: string;
}

export interface JREGradingReport {
  question_key: QuestionKey;
  overall_score: number;
  band: GradingBand;
  detected_stance: string;
  executive_summary: string;
  rubric_dimensions: RubricDimensionScore[];
  eo_guardrails: EOStyleGuardrailCheck[];
  trap_results: TrapCheckResult[];
  paragraph_critiques: ParagraphCritique[];
  deterministic_metrics: Record<string, number | string[]>;
  next_practice_actions: string[];
}

export interface AttemptOut {
  id: number;
  paper_id: number;
  paper_code?: string;
  paper_title_zh?: string;
  paper_title_en?: string;
  user_id: number | null;
  question_key: QuestionKey;
  draft_text: string;
  word_count: number;
  elapsed_seconds: number;
  status: "draft" | "graded";
  grading_json: JREGradingReport | null;
  overall_score: number | null;
  created_at: string;
  updated_at: string;
}

export interface AttemptsListResponse {
  items: AttemptOut[];
}

export interface GradeResponse {
  attempt: AttemptOut | null;
  grading: JREGradingReport;
  persisted: boolean;
}

// ---- Dashboard ----

export interface TensionBreakdownItem {
  tension: string;
  count: number;
  avg_score: number | null;
}

export interface DashboardStatsResponse {
  total_attempts: number;
  graded_attempts: number;
  average_score: number | null;
  dimension_averages: Record<string, number>;
  tension_breakdown: TensionBreakdownItem[];
  recent_attempts: AttemptOut[];
  weak_spots: string[];
  quota: QuotaSummary;
}

// ---- Admin ----

export interface NewsSourceOut {
  id: number;
  pack_id: string;
  name: string;
  url: string;
  source_type: string;
  language: string;
  category: string;
  is_enabled: boolean;
  last_fetched_at: string | null;
  last_status: string | null;
  created_at: string;
}

export interface PipelineJobOut {
  id: number;
  job_type: string;
  pack_id: string;
  status: string;
  progress_json?: Record<string, unknown>;
  result_paper_ids?: number[];
  result_paper_ids_json?: number[];
  error_message: string | null;
  triggered_by: number | null;
  started_at: string;
  finished_at: string | null;
}

export interface CrawlRunResponse {
  job: PipelineJobOut;
  fetched_articles: number;
  created_clusters: number;
}

export interface SchedulerSettingsOut {
  id?: number;
  pack_id: string;
  enabled: boolean;
  cron_expr: string;
  timezone: string;
  daily_paper_count: number;
  default_mode: DifficultyMode;
  updated_at?: string;
}

export interface DailyPipelineRunResponse {
  job: PipelineJobOut;
  generated_papers: ExamPaperSummary[];
}

export interface LLMProviderOut {
  id: number;
  name: string;
  provider_type: ProviderType;
  base_url: string | null;
  api_key_masked?: string | null;
  has_api_key?: boolean;
  models: string[];
  is_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface LLMProviderTestResponse {
  ok: boolean;
  latency_ms: number;
  message: string;
}

export interface LLMRoutingOut {
  id?: number;
  stage: LLMStage;
  provider_id: number;
  provider_name?: string;
  model_name: string;
  temperature: number;
  max_tokens: number;
  updated_at?: string;
}

export interface UsageByStage {
  stage: string;
  calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  cost_usd: number;
}

export interface UsageLogItem {
  id: number;
  stage: string;
  provider_name: string;
  model_name: string;
  is_byok: boolean;
  prompt_tokens: number;
  completion_tokens: number;
  estimated_cost_usd: number;
  latency_ms: number;
  status: string;
  error_message: string | null;
  created_at: string;
}

export interface LLMUsageResponse {
  total_calls: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_cost_usd: number;
  by_stage: UsageByStage[];
  recent_logs: UsageLogItem[];
}

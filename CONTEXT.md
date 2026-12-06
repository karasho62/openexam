# OpenExam Domain Context & Architecture Invariants

## Ubiquitous Language (Glossary)

- **ExamPack (`pack_id`)**: A self-contained plugin module under `apps/api/app/packs/<pack_id>/` implementing the `ExamPack` protocol. Defines default news/source seeds, policy/topic taxonomy, structured schemas, clean-room prompts, deterministic verifiers, grading rubrics, and print PDF templates. The inaugural pack is `hk-jre`.
- **NewsSource**: A configured RSS/Atom or manual feed scoped to an `ExamPack`. Crawled politely with `robots.txt` compliance and per-domain rate limits.
- **NewsArticle**: A deduplicated raw ingested item (`url_hash`) with title, summary, optional extracted plain text (only for open public non-paywalled pages), publication timestamp, and source attribution.
- **PolicyCluster**: A daily synthesis grouping 1..K related `NewsArticle` records into one high-tension public policy topic with identified stakeholders, tension archetype, and exam-worthiness score (`0–100`).
- **TensionArchetype**: One of the 6 recurring policy trade-off structures in HK JRE:
  1. `welfare_distribution` (民生與福利分配 — 公平 vs 效率)
  2. `economy_industry` (經濟與產業政策 — 效率 vs 長遠競爭力)
  3. `regulation_freedom` (規管與自由的張力 — 公共保障 vs 選擇自由)
  4. `resources_environment` (公共資源與環境 — 發展 vs 可持續性)
  5. `social_consensus` (社會共識與價值衝突 — 個人自由 vs 社會規範)
  6. `tech_new_economy` (科技與新經濟監管 — 創新效率 vs 從業員生計)
- **ExamPaper**: A generated, verified, bilingual mock exam (for `hk-jre`: 1 Chinese Policy Question + 1 English Multi-File Case Study Question + Dual-Stance Model Answers + Trap-by-Trap Marking Analysis + `VerificationReport`).
- **PlantedTrap**: A deliberate analytical pitfall embedded into a paper (`denominator_mix`, `overlap_double_count`, `cashflow_timing`, `statutory_power`, `non_distinct_measures`, `non_representative_sample`, `incentive_distortion`) paired with deterministic ground-truth checks.
- **DifficultyMode**: `realistic` (evidence-hardened modern JRE with multi-file Data Files and analytical traps) or `foundation` (framework-guided with explicit 5-layer essay scaffold and 4-dimension/7-recommendation checklists).
- **LLM Stage**: One of 5 logical routing slots (`fast_screen`, `blueprint`, `paper_draft`, `answer_key`, `grader`) mapped independently to external providers/models.
- **BYOK (Bring Your Own Key)**: Optional request-scoped credentials sent via HTTP headers (`X-OpenExam-BYOK-*`). Never persisted to disk or database and never logged.

## Non-Negotiable Invariants

1. **Clean-Room Copyright Hygiene**: Never commit or redistribute third-party copyrighted books, commercial app questions, or full copyrighted media articles. Always separate factual policy anchors (with source URL + date) from explicitly labeled fictional scenario data.
2. **Deterministic Math Gate**: Every generated `ExamPaper` MUST pass `pack.verify_paper()` (safe AST arithmetic verification of totals, percentages, ratios, and cash-flow formulas) before publication. Never use Python `eval()`.
3. **Secrets Never Leak**: Stored LLM API keys are Fernet-encrypted at rest (`api_key_encrypted`). Admin API responses return only masked hints (`sk-...1234`), never plaintext.
4. **Guest-First, RBAC-Guarded**: Guests can read papers, inspect Data Files, download PDFs, and run BYOK grading without login. Admin endpoints MUST enforce `role == "admin"`. Server-funded LLM endpoints MUST enforce authenticated quotas (or admin privilege).
5. **Non-Unique Stance Fairness**: JRE grading MUST NOT penalize a candidate for choosing Support vs. Oppose; grading evaluates analytical rigor, denominator accuracy, steelmanning, statutory feasibility, and civil-service prose quality.

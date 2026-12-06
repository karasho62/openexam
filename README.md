# OpenExam

**Open-source, plugin-based AI exam synthesis, practice simulator, rubric grader, and print-ready PDF platform — launching with Hong Kong Civil Service JRE (`packs/hk-jre`).**

> **Clean-Room & Copyright Notice**: OpenExam contains **zero** copyrighted exam papers, textbooks, or third-party essays. All exam blueprints, policy-tension taxonomies, analytical trap rules, deterministic verifiers, and grading rubrics are clean-room abstractions. News ingestion respects `robots.txt` and extracts factual policy context with full source attribution rather than republishing full copyrighted articles.

## Key Capabilities

- **Daily HK Official & Mainstream Media Ingestion**: Ships with **17 verified Hong Kong RSS feeds** (GovHK Press Releases TC/EN, news.gov.hk TC/EN, RTHK TC/EN, SCMP HK/Business, Ming Pao Main/HK/Instant/Economy/Editorial) plus admin-managed custom feeds, deduplication, and daily policy-tension clustering.
- **Automated Daily Bilingual Mock Paper Generation (`N >= 1`/day)**: Configurable cron scheduler synthesizes complete Chinese Policy Papers + English Multi-File Case Studies (Files A–D, clearly labeled fictional scenario tables, planted analytical traps, non-unique dual-stance model answers, and examiner rubrics).
- **Deterministic Math & Consistency Verifier**: Programmatically recomputes every generated table total, percentage, denominator ratio, and cash-flow gap via a safe AST evaluator before saving — automatically feeding precise diagnostics back into the LLM repair loop if anything mismatches.
- **Dual-Mode JRE Pedagogy**:
  - `realistic` (default): Evidence-hardened modern policy analysis with denominator, cash-flow, statutory-authority, and two-distinct-measures traps.
  - `foundation`: Framework-guided training with structured 5-layer essay outlines and 4-dimension / 7-recommendation checklists.
- **Plugin-First `ExamPack` Architecture**: Core engine is exam-agnostic. Add future exams (`packs/cn-shenlun`, `packs/ielts-writing`, `packs/case-interview`) by implementing the `ExamPack` protocol.
- **Multi-Provider Tiered LLM Gateway + BYOK**: Supports OpenAI, Anthropic, Google Gemini, and any OpenAI-compatible endpoint (DeepSeek, OpenRouter, Qwen, Ollama) with Fernet-encrypted server keys, per-stage routing (`fast_screen`, `blueprint`, `paper_draft`, `answer_key`, `grader`), token/cost ledger, and zero-persistence BYOK headers for visitors.
- **Zero-Friction Guest Access + Multi-User + RBAC Admin**: Guests browse papers, inspect Data Files, export authentic PDF booklets (with 300-char Chinese grid paper & English lined sheets), and try BYOK grading immediately; registered users unlock saved drafts, paragraph-by-paragraph AI critique history, weak-spot tracking, and daily quotas; admins control sources, schedulers, LLM routing, and quotas.

## Quick Start (Local Development)

### 1. Backend (`apps/api`)
```bash
cp .env.example .env
cd apps/api
uv sync --python 3.12
uv run uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (`apps/web`)
```bash
cd apps/web
npm install
npm run dev
```

Open **http://localhost:3000** (API docs at **http://localhost:8000/docs**).
Default bootstrap admin (change in `.env`): `admin@openexam.local` / `ChangeMe123!`.

### 3. Docker Compose (One-Command Self-Hosting)
```bash
cp .env.example .env
# Default (zero-config SQLite):
docker compose up --build

# Production profile with PostgreSQL 16 (waits for pg_isready healthcheck):
DATABASE_URL=postgresql+asyncpg://openexam:openexam@postgres:5432/openexam \
  docker compose --profile postgres up --build
```

### 4. Database Migrations (Alembic)
```bash
cd apps/api
uv run alembic upgrade head
```

## Documentation

- [CONTEXT.md](CONTEXT.md) — Domain model, vocabulary, and system invariants.
- [docs/api-contract.md](docs/api-contract.md) — Backend ↔ Frontend REST API specification.
- [docs/adr/0001-exam-pack-plugin-architecture.md](docs/adr/0001-exam-pack-plugin-architecture.md)
- [docs/adr/0002-deterministic-table-and-trap-verification.md](docs/adr/0002-deterministic-table-and-trap-verification.md)

## License

Apache-2.0. See [LICENSE](LICENSE).

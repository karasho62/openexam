---
name: project-stack
description: >-
  OpenExam monorepo tech stack, directory boundaries, exact dev/test/lint/build
  commands, and project-specific pitfalls for contributors and coding agents.
---

# OpenExam Project Stack Guide

## Tech Stack
- **Backend (`apps/api`)**: Python 3.12 (`uv`), FastAPI, SQLAlchemy 2.0 (async), SQLite (`aiosqlite`) default / PostgreSQL (`asyncpg`) optional, Pydantic v2, `httpx`, `feedparser`, `trafilatura`, `APScheduler`, `argon2-cffi`, `PyJWT`, `cryptography` (Fernet), Jinja2 + Headless Chromium/Playwright PDF export.
- **Frontend (`apps/web`)**: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, Lucide icons, Vitest + Testing Library.

## Directory Boundaries
- `apps/api/app/packs/base.py` & `registry.py`: Exam-agnostic plugin protocol. Do NOT hardcode JRE-specific strings here.
- `apps/api/app/packs/hk_jre/`: All Hong Kong JRE sources, 6 tension archetypes, schemas, prompts, deterministic math verifier, mock fixtures, and PDF templates.
- `apps/api/app/llm/`: Multi-provider LLM gateway, Fernet encryption, tiered routing, usage ledger, `MockProvider`.
- `apps/api/app/crawler/`: Polite RSS/HTML fetcher, deduplicator, policy-tension clusterer.
- `apps/web/src/lib/api.ts`: Single typed client talking to `NEXT_PUBLIC_API_BASE_URL` with `credentials: "include"` + optional BYOK headers.

## Runnable Commands
- Backend tests: `cd apps/api && uv run pytest -v`
- Backend lint: `cd apps/api && uv run ruff check app tests`
- Backend dev server: `cd apps/api && uv run uvicorn app.main:app --reload --port 8000`
- Backend live crawl CLI: `cd apps/api && uv run python -m app.cli crawl --pack hk-jre`
- Frontend typecheck: `cd apps/web && npm run typecheck`
- Frontend tests: `cd apps/web && npm run test`
- Frontend build: `cd apps/web && npm run build`

## Project-Specific Pitfalls
- Pin Python to `3.12` (`uv sync --python 3.12`) for reliable wheels on macOS arm64.
- Never use `eval()` in `verifier.py`; use the restricted AST arithmetic evaluator only.
- Never persist or log BYOK API keys sent in request headers.
- SQLite async sessions must use `expire_on_commit=False` and avoid nested write transactions in concurrent tasks.

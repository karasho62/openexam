# ADR-0001: Exam Pack Plugin Architecture

- **Status**: Accepted
- **Date**: 2026-12-06

## Context

OpenExam starts with the Hong Kong Joint Recruitment Examination (JRE), which has domain-specific requirements: Hong Kong bilingual official/media RSS ingestion, 6 public-policy tension archetypes, multi-file English case studies, Chinese 300-char grid answer booklets, and deterministic arithmetic/trap verifiers. At the same time, OpenExam is an open-source platform intended to expand to other high-rigor exams (e.g., Mainland China Civil Service Shenlun, IELTS Writing, GMAT AWA, Management Consulting Cases).

## Decision

Separate OpenExam into two cleanly bounded layers:
1. **Core Platform (`apps/api/app/{db,auth,llm,crawler,pipeline,services,routers}`)**: Owns persistence, multi-user RBAC & quotas, multi-provider LLM gateway & tiered routing, polite RSS/HTML ingestion, job scheduling, repair-loop orchestration, and PDF rendering.
2. **Pluggable Exam Packs (`apps/api/app/packs/<pack_id>/`)**: Each pack implements the `ExamPack` protocol defined in `apps/api/app/packs/base.py`, supplying:
   - Default source seeds (`default_sources`)
   - Domain taxonomy & modes (`taxonomy`, `modes`)
   - Prompt builders for clustering, blueprinting, paper drafting, answer-key synthesis, and rubric grading
   - Deterministic `verify_paper()` hook returning structured `VerificationReport` diagnostics for automated repair loops
   - `render_pdf_html()` producing print-ready HTML/CSS tailored to the exam's official paper conventions

## Consequences

- Adding a new exam requires zero edits to auth, scheduler, LLM routing, or database schema.
- Complex exams retain full Python expressiveness for deterministic math/format verification rather than being constrained to YAML-only templates.

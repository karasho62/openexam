# ADR-0002: Deterministic Table & Trap Verification Gate

- **Status**: Accepted
- **Date**: 2026-12-06

## Context

High-rigor JRE mock papers embed quantitative tables, percentages, ratios, and financial cash-flow scenarios with deliberate analytical traps (e.g., denominator mixing, overlapping sets, upfront cash gaps vs. accounting deficits). LLMs frequently hallucinate column totals or arithmetic percentages, which destroys candidate trust in an exam platform.

## Decision

Every generated exam paper MUST carry structured numeric metadata (`tables` with explicit columns/rows/total checks and `math_assertions` specifying `expression`, `expected`, `tolerance`, and `description`) and pass a **deterministic Python verifier** (`apps/api/app/packs/hk_jre/verifier.py`) using a restricted `ast` arithmetic evaluator (`+`, `-`, `*`, `/`, `min`, `max`, `round`, `abs` only — no `eval()`).

If verification fails, the pipeline feeds the exact list of structured calculation/schema errors back to the `paper_draft` LLM stage for up to 2 automatic repair iterations. The final `VerificationReport` is persisted alongside the paper and displayed transparently to candidates.

## Consequences

- Eliminates silent arithmetic bugs in generated mock papers.
- Makes the exam quality bar machine-testable in CI via unit tests.
- Adds minimal latency (milliseconds in Python; repair LLM call only triggers on genuine mismatch).

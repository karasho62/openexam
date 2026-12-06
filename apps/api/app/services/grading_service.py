"""AI essay grading service combining deterministic pack metrics with LLM rubric evaluation."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.byok import BYOKConfig
from app.db.models import ExamAttempt, ExamPaper, User
from app.llm.router import LLMRouter
from app.packs.base import ExamPack
from app.packs.hk_jre.schemas import JREGradingReport


def compute_word_count(
    question_key: str,
    essay_text: str,
    deterministic_metrics: dict[str, Any] | None = None,
) -> int:
    """Determine accurate word/character count from pack metrics or direct fallback."""
    if deterministic_metrics:
        for key in ("word_count", "char_count", "cjk_char_count"):
            val = deterministic_metrics.get(key)
            if isinstance(val, (int, float)) and val >= 0:
                return int(val)
    text = (essay_text or "").strip()
    if not text:
        return 0
    if question_key == "en":
        return len(text.split())
    return len("".join(text.split()))


async def grade_essay(
    *,
    db: AsyncSession,
    pack: ExamPack,
    llm_router: LLMRouter,
    paper: ExamPaper,
    question_key: Literal["cn", "en"],
    essay_text: str,
    elapsed_seconds: int = 0,
    user: User | None = None,
    attempt_id: int | None = None,
    byok: BYOKConfig | None = None,
) -> tuple[ExamAttempt | None, JREGradingReport, bool]:
    """Run deterministic essay metrics + LLM grader and persist ExamAttempt if authenticated."""
    metrics = pack.compute_deterministic_essay_metrics(question_key, essay_text)
    prompt_spec = pack.build_grading_prompt(
        paper_json=paper.paper_json,
        answer_key_json=paper.answer_key_json,
        question_key=question_key,
        essay_text=essay_text,
        difficulty_mode=paper.difficulty_mode,
    )

    report, _ = await llm_router.complete_json(
        stage="grader",
        system_prompt=prompt_spec.system_prompt,
        user_prompt=prompt_spec.user_prompt,
        response_model=JREGradingReport,
        byok=byok,
        user_id=user.id if user is not None else None,
        context={
            "question_key": question_key,
            "essay_text": essay_text,
            "paper_json": paper.paper_json,
            "answer_key_json": paper.answer_key_json,
            "deterministic_metrics": metrics,
            "difficulty_mode": paper.difficulty_mode,
        },
    )

    merged_metrics: dict[str, int | float | list[str]] = dict(report.deterministic_metrics)
    for k, v in metrics.items():
        if isinstance(v, (int, float, list)):
            merged_metrics[k] = v

    final_report = report.model_copy(
        update={
            "question_key": question_key,
            "deterministic_metrics": merged_metrics,
        }
    )

    if user is None:
        return None, final_report, False

    attempt: ExamAttempt | None = None
    if attempt_id is not None:
        res = await db.execute(
            select(ExamAttempt).where(
                ExamAttempt.id == attempt_id,
                ExamAttempt.user_id == user.id,
                ExamAttempt.paper_id == paper.id,
            )
        )
        attempt = res.scalar_one_or_none()
        if attempt is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attempt not found.",
            )
    else:
        attempt = ExamAttempt(
            paper_id=paper.id,
            user_id=user.id,
            question_key=question_key,
        )
        db.add(attempt)

    attempt.question_key = question_key
    attempt.draft_text = essay_text
    attempt.word_count = compute_word_count(question_key, essay_text, merged_metrics)
    attempt.elapsed_seconds = max(0, int(elapsed_seconds))
    attempt.status = "graded"
    attempt.grading_json = final_report.model_dump()
    attempt.overall_score = float(final_report.overall_score)

    await db.commit()
    await db.refresh(attempt)
    return attempt, final_report, True

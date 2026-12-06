"""Domain services for OpenExam (grading, PDF export)."""

from app.services.grading_service import compute_word_count, grade_essay

__all__ = ["compute_word_count", "grade_essay"]

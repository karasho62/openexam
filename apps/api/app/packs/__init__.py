"""Pluggable Exam Pack subsystem and built-in pack registration."""

from __future__ import annotations

from app.packs.registry import ExamPackRegistry, registry


def register_builtin_packs() -> None:
    """Register all built-in ExamPacks shipped with OpenExam."""
    from app.packs.hk_jre.pack import HKJREPack

    if "hk-jre" not in registry.list_ids():
        registry.register(HKJREPack())


__all__ = ["ExamPackRegistry", "register_builtin_packs", "registry"]

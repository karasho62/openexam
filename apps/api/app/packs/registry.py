"""ExamPack plugin registry (exam-agnostic core)."""

from __future__ import annotations

from app.packs.base import ExamPack, PackMetadata


class ExamPackRegistry:
    def __init__(self) -> None:
        self._packs: dict[str, ExamPack] = {}

    def register(self, pack: ExamPack) -> None:
        self._packs[pack.pack_id] = pack

    def get(self, pack_id: str) -> ExamPack:
        if pack_id not in self._packs:
            raise KeyError(f"Unknown exam pack: {pack_id}")
        return self._packs[pack_id]

    def list_packs(self) -> list[PackMetadata]:
        return [pack.get_metadata() for pack in self._packs.values()]

    def list_ids(self) -> list[str]:
        return list(self._packs.keys())


registry = ExamPackRegistry()

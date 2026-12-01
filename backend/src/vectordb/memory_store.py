"""In-process vector store used for tests and zero-dependency deployments."""

from __future__ import annotations

import asyncio
import math

from src.vectordb.base import (
    BaseVectorStore,
    SearchResult,
    VectorRecord,
    normalize_where,
)


class MemoryVectorStore(BaseVectorStore):
    provider_name = "memory"

    def __init__(self, dimension: int = 384) -> None:
        self.dimension = dimension
        self._records: dict[str, VectorRecord] = {}
        self._lock = asyncio.Lock()

    @staticmethod
    def _cosine(left: list[float], right: list[float]) -> float:
        if len(left) != len(right) or not left:
            return 0.0
        dot = sum(a * b for a, b in zip(left, right, strict=False))
        left_norm = math.sqrt(sum(value * value for value in left))
        right_norm = math.sqrt(sum(value * value for value in right))
        if left_norm == 0 or right_norm == 0:
            return 0.0
        return dot / (left_norm * right_norm)

    @staticmethod
    def _matches(metadata: dict, filters: dict) -> bool:
        return all(metadata.get(key) == value for key, value in filters.items())

    async def upsert(self, records: list[VectorRecord]) -> None:
        async with self._lock:
            for record in records:
                if len(record.embedding) != self.dimension:
                    raise ValueError(
                        f"Embedding dimension mismatch: expected {self.dimension}, "
                        f"got {len(record.embedding)}"
                    )
                self._records[record.id] = record

    async def query(
        self,
        embedding: list[float],
        *,
        top_k: int,
        where: dict[str, object] | None = None,
    ) -> list[SearchResult]:
        filters = normalize_where(where)
        async with self._lock:
            candidates = [
                record
                for record in self._records.values()
                if self._matches(record.metadata, filters)
            ]
        scored = [
            SearchResult(
                id=record.id,
                text=record.text,
                metadata=dict(record.metadata),
                score=self._cosine(embedding, record.embedding),
            )
            for record in candidates
        ]
        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:top_k]

    async def delete(self, where: dict[str, object]) -> None:
        filters = normalize_where(where)
        async with self._lock:
            keys = [
                key
                for key, record in self._records.items()
                if self._matches(record.metadata, filters)
            ]
            for key in keys:
                self._records.pop(key, None)

    async def count(self) -> int:
        async with self._lock:
            return len(self._records)

    async def health(self) -> tuple[bool, str]:
        return True, f"in-memory store ({await self.count()} vectors)"

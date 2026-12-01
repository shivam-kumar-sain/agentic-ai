"""Vector store contracts and shared helpers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

MetadataValue = str | int | float | bool


@dataclass
class VectorRecord:
    id: str
    text: str
    embedding: list[float]
    metadata: dict[str, MetadataValue] = field(default_factory=dict)


@dataclass
class SearchResult:
    id: str
    text: str
    metadata: dict[str, Any]
    score: float


def normalize_where(where: dict[str, Any] | None) -> dict[str, MetadataValue]:
    """Drop empty filters and coerce values to Chroma compatible metadata."""
    result: dict[str, MetadataValue] = {}
    if not where:
        return result
    for key, value in where.items():
        if value is None:
            continue
        if isinstance(value, (str, int, float, bool)):
            result[key] = value
        else:
            result[key] = str(value)
    return result


class BaseVectorStore(ABC):
    """Abstract semantic vector storage."""

    provider_name: str
    dimension: int

    @abstractmethod
    async def upsert(self, records: list[VectorRecord]) -> None:
        """Insert or update records."""

    @abstractmethod
    async def query(
        self,
        embedding: list[float],
        *,
        top_k: int,
        where: dict[str, Any] | None = None,
    ) -> list[SearchResult]:
        """Return the most similar records, highest score first."""

    @abstractmethod
    async def delete(self, where: dict[str, Any]) -> None:
        """Delete every record matching the filter."""

    @abstractmethod
    async def count(self) -> int:
        """Return the number of stored records."""

    @abstractmethod
    async def health(self) -> tuple[bool, str]:
        """Report store availability."""

    async def close(self) -> None:
        """Release resources."""
        return None

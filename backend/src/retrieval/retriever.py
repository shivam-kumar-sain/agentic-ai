"""Retrieval pipeline with optional caching."""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from typing import Any

from src.core.cache import CacheService
from src.core.config import Settings
from src.embeddings.base import BaseEmbeddingProvider
from src.vectordb.base import BaseVectorStore


@dataclass(frozen=True)
class RetrievedChunk:
    document_id: str
    document_name: str
    chunk_index: int
    text: str
    score: float

    def to_citation(self) -> dict[str, Any]:
        snippet = self.text.strip()
        if len(snippet) > 400:
            snippet = snippet[:400].rstrip() + "..."
        return {
            "document_id": self.document_id,
            "document_name": self.document_name,
            "chunk_index": self.chunk_index,
            "score": round(self.score, 4),
            "snippet": snippet,
        }

    def to_cache(self) -> dict[str, Any]:
        return {
            "document_id": self.document_id,
            "document_name": self.document_name,
            "chunk_index": self.chunk_index,
            "text": self.text,
            "score": self.score,
        }

    @classmethod
    def from_cache(cls, data: dict[str, Any]) -> RetrievedChunk:
        return cls(
            document_id=str(data["document_id"]),
            document_name=str(data["document_name"]),
            chunk_index=int(data["chunk_index"]),
            text=str(data["text"]),
            score=float(data["score"]),
        )


class Retriever:
    """Embeds a query and performs a user-scoped semantic search."""

    def __init__(
        self,
        embeddings: BaseEmbeddingProvider,
        vector_store: BaseVectorStore,
        settings: Settings,
        cache: CacheService | None = None,
    ) -> None:
        self._embeddings = embeddings
        self._vector_store = vector_store
        self._settings = settings
        self._cache = cache

    @staticmethod
    def _cache_key(
        query: str,
        *,
        user_id: uuid.UUID,
        knowledge_base_id: uuid.UUID | None,
        top_k: int,
    ) -> str:
        raw = f"{user_id}|{knowledge_base_id}|{top_k}|{query.strip().lower()}"
        return f"app:rag:{hashlib.sha256(raw.encode('utf-8')).hexdigest()}"

    async def retrieve(
        self,
        query: str,
        *,
        user_id: uuid.UUID,
        knowledge_base_id: uuid.UUID | None = None,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        query = query.strip()
        if not query:
            return []
        limit = top_k or self._settings.rag_top_k
        cache_key = self._cache_key(
            query,
            user_id=user_id,
            knowledge_base_id=knowledge_base_id,
            top_k=limit,
        )
        if self._cache is not None:
            cached = await self._cache.get_json(cache_key)
            if cached:
                return [RetrievedChunk.from_cache(item) for item in cached]

        where: dict[str, Any] = {"user_id": str(user_id)}
        if knowledge_base_id is not None:
            where["knowledge_base_id"] = str(knowledge_base_id)

        embedding = await self._embeddings.embed_query(query)
        results = await self._vector_store.query(embedding, top_k=limit, where=where)
        chunks: list[RetrievedChunk] = []
        for result in results:
            metadata = result.metadata or {}
            if not result.text.strip():
                continue
            chunks.append(
                RetrievedChunk(
                    document_id=str(metadata.get("document_id", "")),
                    document_name=str(metadata.get("document_name", "unknown")),
                    chunk_index=int(metadata.get("chunk_index", 0) or 0),
                    text=result.text,
                    score=float(result.score),
                )
            )
        if self._cache is not None and chunks:
            await self._cache.set_json(
                cache_key,
                [chunk.to_cache() for chunk in chunks],
                ttl=min(self._settings.cache_ttl_seconds, 300),
            )
        return chunks

    async def invalidate(self) -> None:
        """Cache is query-keyed; document mutations rely on short TTLs."""
        return None

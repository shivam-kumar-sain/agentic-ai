"""ChromaDB persistent vector store adapter."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from src.core.exceptions import ServiceUnavailableError
from src.core.logging import get_logger
from src.vectordb.base import (
    BaseVectorStore,
    SearchResult,
    VectorRecord,
    normalize_where,
)

logger = get_logger(__name__)


class ChromaVectorStore(BaseVectorStore):
    provider_name = "chroma"

    def __init__(self, path: Path, dimension: int = 384) -> None:
        self.dimension = dimension
        self._path = path
        self._client: Any | None = None
        self._collection: Any | None = None
        self._lock = asyncio.Lock()

    @property
    def collection_name(self) -> str:
        return f"documents_{self.dimension}"

    def _create_collection(self) -> Any:
        import chromadb
        from chromadb.config import Settings as ChromaSettings

        self._path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(self._path),
            settings=ChromaSettings(anonymized_telemetry=False, allow_reset=False),
        )
        return self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    async def _get_collection(self) -> Any:
        if self._collection is not None:
            return self._collection
        async with self._lock:
            if self._collection is None:
                try:
                    self._collection = await asyncio.to_thread(self._create_collection)
                    logger.info(
                        "Chroma collection ready: %s", self.collection_name
                    )
                except Exception as exc:
                    logger.exception("Unable to initialise ChromaDB")
                    raise ServiceUnavailableError(
                        "Vector store is unavailable"
                    ) from exc
        return self._collection

    @staticmethod
    def _filter(where: dict[str, Any] | None) -> dict[str, Any] | None:
        filters = normalize_where(where)
        if not filters:
            return None
        clauses = [{key: {"$eq": value}} for key, value in filters.items()]
        return clauses[0] if len(clauses) == 1 else {"$and": clauses}

    async def upsert(self, records: list[VectorRecord]) -> None:
        if not records:
            return
        collection = await self._get_collection()

        def _upsert() -> None:
            collection.upsert(
                ids=[record.id for record in records],
                embeddings=[record.embedding for record in records],
                documents=[record.text for record in records],
                metadatas=[dict(record.metadata) for record in records],
            )

        try:
            await asyncio.to_thread(_upsert)
        except Exception as exc:
            logger.exception("Chroma upsert failed")
            raise ServiceUnavailableError("Vector store write failed") from exc

    async def query(
        self,
        embedding: list[float],
        *,
        top_k: int,
        where: dict[str, object] | None = None,
    ) -> list[SearchResult]:
        collection = await self._get_collection()
        where_filter = self._filter(where)

        def _query() -> dict[str, Any]:
            return collection.query(
                query_embeddings=[embedding],
                n_results=max(top_k, 1),
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )

        try:
            result = await asyncio.to_thread(_query)
        except Exception as exc:
            logger.exception("Chroma query failed")
            raise ServiceUnavailableError("Vector store query failed") from exc

        ids = (result.get("ids") or [[]])[0]
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        results: list[SearchResult] = []
        for index, record_id in enumerate(ids):
            distance = float(distances[index]) if index < len(distances) else 1.0
            results.append(
                SearchResult(
                    id=str(record_id),
                    text=str(documents[index]) if index < len(documents) else "",
                    metadata=dict(metadatas[index] or {}) if index < len(metadatas) else {},
                    score=max(0.0, min(1.0, 1.0 - distance)),
                )
            )
        return results

    async def delete(self, where: dict[str, object]) -> None:
        collection = await self._get_collection()
        where_filter = self._filter(where)
        if not where_filter:
            return

        def _delete() -> None:
            collection.delete(where=where_filter)

        try:
            await asyncio.to_thread(_delete)
        except Exception as exc:
            logger.exception("Chroma delete failed")
            raise ServiceUnavailableError("Vector store delete failed") from exc

    async def count(self) -> int:
        collection = await self._get_collection()
        try:
            return int(await asyncio.to_thread(collection.count))
        except Exception as exc:
            logger.exception("Chroma count failed")
            raise ServiceUnavailableError("Vector store is unavailable") from exc

    async def health(self) -> tuple[bool, str]:
        try:
            collection = await self._get_collection()
            count = await asyncio.to_thread(collection.count)
            return True, f"chroma collection {self.collection_name} ({count} vectors)"
        except Exception as exc:
            return False, str(exc)

    async def close(self) -> None:
        self._collection = None
        self._client = None

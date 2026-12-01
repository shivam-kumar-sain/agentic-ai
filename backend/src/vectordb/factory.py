"""Vector store factory."""

from __future__ import annotations

from src.core.config import Settings
from src.vectordb.base import BaseVectorStore
from src.vectordb.chroma_store import ChromaVectorStore
from src.vectordb.memory_store import MemoryVectorStore


def create_vector_store(settings: Settings) -> BaseVectorStore:
    if settings.vector_store_provider == "chroma":
        return ChromaVectorStore(
            settings.chroma_path_resolved, dimension=settings.embedding_dimension
        )
    return MemoryVectorStore(dimension=settings.embedding_dimension)

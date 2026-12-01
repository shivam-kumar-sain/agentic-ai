"""Embedding provider factory."""

from __future__ import annotations

from src.core.config import Settings
from src.embeddings.base import BaseEmbeddingProvider
from src.embeddings.hash_embeddings import HashEmbeddingProvider
from src.embeddings.sentence_transformer_embeddings import (
    SentenceTransformerEmbeddingProvider,
)


def create_embedding_provider(settings: Settings) -> BaseEmbeddingProvider:
    if settings.embedding_provider == "sentence_transformers":
        return SentenceTransformerEmbeddingProvider(
            settings.embedding_model, settings.embedding_dimension
        )
    return HashEmbeddingProvider(settings.embedding_dimension)

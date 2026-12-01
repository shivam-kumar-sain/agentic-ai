"""Local sentence-transformers embedding provider (optional ML extra)."""

from __future__ import annotations

import asyncio
from typing import Any

from src.core.exceptions import ServiceUnavailableError
from src.embeddings.base import BaseEmbeddingProvider


class SentenceTransformerEmbeddingProvider(BaseEmbeddingProvider):
    provider_name = "sentence_transformers"

    def __init__(self, model_name: str, dimension: int = 384) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self._model: Any | None = None
        self._lock = asyncio.Lock()

    async def _get_model(self) -> Any:
        if self._model is not None:
            return self._model
        async with self._lock:
            if self._model is None:
                try:
                    from sentence_transformers import SentenceTransformer
                except ImportError as exc:  # pragma: no cover - optional dependency
                    raise ServiceUnavailableError(
                        "sentence-transformers is not installed. "
                        "Install requirements-ml.txt or use EMBEDDING_PROVIDER=hash."
                    ) from exc

                model = await asyncio.to_thread(SentenceTransformer, self.model_name)
                actual = int(model.get_sentence_embedding_dimension() or self.dimension)
                if actual != self.dimension:
                    raise ServiceUnavailableError(
                        f"Embedding dimension mismatch: model returns {actual}, "
                        f"configured EMBEDDING_DIMENSION={self.dimension}"
                    )
                self._model = model
        return self._model

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = await self._get_model()
        embeddings = await asyncio.to_thread(
            model.encode,
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            batch_size=32,
            show_progress_bar=False,
        )
        return [[float(value) for value in row] for row in embeddings]

    async def embed_query(self, text: str) -> list[float]:
        model = await self._get_model()
        embedding = await asyncio.to_thread(
            model.encode,
            [text],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [float(value) for value in embedding[0]]

    async def health(self) -> tuple[bool, str]:
        try:
            import importlib.util

            available = importlib.util.find_spec("sentence_transformers") is not None
        except ImportError:  # pragma: no cover - defensive
            available = False
        if not available:
            return False, "sentence-transformers is not installed"
        state = "loaded" if self._model is not None else "lazy (downloads on first use)"
        return True, f"{self.model_name} ({state})"

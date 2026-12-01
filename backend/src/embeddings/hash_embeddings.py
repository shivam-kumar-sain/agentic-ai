"""Deterministic hashing embeddings.

Useful for offline development and testing. It captures lexical similarity
(uni-grams, bi-grams and character tri-grams) but is not a semantic model.
For production quality retrieval configure ``EMBEDDING_PROVIDER=sentence_transformers``.
"""

from __future__ import annotations

import hashlib
import math
import re

from src.embeddings.base import BaseEmbeddingProvider

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


class HashEmbeddingProvider(BaseEmbeddingProvider):
    provider_name = "hash"
    model_name = "hash-ngram"

    def __init__(self, dimension: int = 384) -> None:
        self.dimension = dimension

    def _hash(self, value: str) -> int:
        digest = hashlib.blake2b(value.encode("utf-8"), digest_size=8).digest()
        return int.from_bytes(digest, byteorder="big", signed=False)

    def _add(self, vector: list[float], value: str, weight: float = 1.0) -> None:
        hashed = self._hash(value)
        index = hashed % self.dimension
        sign = 1.0 if (hashed >> 63) & 1 else -1.0
        vector[index] += sign * weight

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        tokens = _TOKEN_RE.findall(text.lower())
        for token in tokens:
            self._add(vector, token)
        for first, second in zip(tokens, tokens[1:], strict=False):
            self._add(vector, f"{first}_{second}", weight=0.7)
        lowered = text.lower().strip()
        for index in range(len(lowered) - 2):
            self._add(vector, f"#{lowered[index:index + 3]}#", weight=0.3)

        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0.0:
            vector[self._hash(text or "empty") % self.dimension] = 1.0
            return vector
        return [value / norm for value in vector]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    async def health(self) -> tuple[bool, str]:
        return True, f"deterministic hash embeddings ({self.dimension}d)"

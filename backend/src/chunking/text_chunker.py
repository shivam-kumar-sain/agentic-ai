"""Recursive text chunking with overlap."""

from __future__ import annotations

import re

from src.core.config import Settings

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n{2,}")
_WHITESPACE = re.compile(r"[ \t]+")


class TextChunker:
    """Splits text into overlapping chunks suitable for embedding."""

    def __init__(
        self,
        *,
        chunk_size: int = 1000,
        chunk_overlap: int = 150,
        min_chunk_size: int = 50,
    ) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be between 0 and chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size

    @classmethod
    def from_settings(cls, settings: Settings) -> TextChunker:
        return cls(
            chunk_size=settings.rag_chunk_size,
            chunk_overlap=settings.rag_chunk_overlap,
            min_chunk_size=settings.rag_min_chunk_size,
        )

    @staticmethod
    def _normalize(text: str) -> str:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = _WHITESPACE.sub(" ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def _hard_split(self, text: str) -> list[str]:
        step = self.chunk_size - self.chunk_overlap
        pieces: list[str] = []
        start = 0
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            piece = text[start:end].strip()
            if piece:
                pieces.append(piece)
            if end >= len(text):
                break
            start += step
        return pieces

    def split(self, text: str) -> list[str]:
        normalized = self._normalize(text)
        if not normalized:
            return []

        units = [unit.strip() for unit in _SENTENCE_SPLIT.split(normalized) if unit.strip()]
        raw_chunks: list[str] = []
        buffer = ""

        for unit in units:
            if len(unit) > self.chunk_size:
                if buffer:
                    raw_chunks.append(buffer)
                    buffer = ""
                raw_chunks.extend(self._hard_split(unit))
                continue
            candidate = f"{buffer} {unit}".strip() if buffer else unit
            if len(candidate) <= self.chunk_size:
                buffer = candidate
            else:
                if buffer:
                    raw_chunks.append(buffer)
                overlap = (
                    buffer[-self.chunk_overlap :].strip()
                    if self.chunk_overlap and buffer
                    else ""
                )
                buffer = f"{overlap} {unit}".strip()
                if len(buffer) > self.chunk_size:
                    buffer = unit
        if buffer:
            raw_chunks.append(buffer)

        chunks: list[str] = []
        for chunk in raw_chunks:
            if (
                chunks
                and len(chunk) < self.min_chunk_size
                and len(chunks[-1]) + len(chunk) + 1 <= self.chunk_size
            ):
                chunks[-1] = f"{chunks[-1]} {chunk}".strip()
            else:
                chunks.append(chunk)
        return chunks

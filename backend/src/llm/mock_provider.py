"""Deterministic offline LLM provider.

This provider keeps the entire application runnable and testable without any
external API key. It is intentionally simple and must not be used as a real
reasoning engine.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator
from typing import Any

from src.llm.base import (
    BaseLLMProvider,
    ChatMessage,
    LLMResponse,
    LLMStreamChunk,
    LLMUsage,
    estimate_tokens,
)


class MockLLMProvider(BaseLLMProvider):
    provider_name = "mock"
    default_model = "mock-1"

    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        last_user = next(
            (message.content for message in reversed(messages) if message.role == "user"),
            "",
        )
        content = self._render(last_user)
        prompt_text = "\n".join(message.content for message in messages)
        return LLMResponse(
            content=content,
            model=model or self.default_model,
            usage=LLMUsage(
                prompt_tokens=estimate_tokens(prompt_text),
                completion_tokens=estimate_tokens(content),
            ),
        )

    async def stream(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[LLMStreamChunk]:
        last_user = next(
            (message.content for message in reversed(messages) if message.role == "user"),
            "",
        )
        content = self._render(last_user)
        for token in re.findall(r"\S+\s*", content):
            yield LLMStreamChunk(delta=token)
            await asyncio.sleep(0)
        prompt_text = "\n".join(message.content for message in messages)
        yield LLMStreamChunk(
            delta="",
            usage=LLMUsage(
                prompt_tokens=estimate_tokens(prompt_text),
                completion_tokens=estimate_tokens(content),
            ),
        )

    async def health(self) -> tuple[bool, str]:
        return True, "offline mock provider"

    @staticmethod
    def _render(prompt: str) -> str:
        prompt = prompt.strip() or "(empty prompt)"
        return (
            "Offline mode is enabled, so this is a deterministic mock response.\n\n"
            f"You said: {prompt}\n\n"
            "Configure LLM_PROVIDER=openai with a valid LLM_BASE_URL, LLM_API_KEY "
            "and LLM_MODEL to enable real model responses."
        )

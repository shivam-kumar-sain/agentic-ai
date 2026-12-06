"""LLM provider contracts shared by all adapters."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)
    # Provider-specific metadata that must be echoed back verbatim.
    # Gemini 4/3 use this for thought signatures on function calls.
    extra_content: dict[str, Any] | None = None

    def arguments_json(self) -> str:
        return json.dumps(self.arguments)


@dataclass
class ChatMessage:
    role: str
    content: str = ""
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[ToolCall] | None = None


@dataclass
class LLMUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class LLMResponse:
    content: str
    model: str
    usage: LLMUsage
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: str = "stop"


@dataclass
class LLMStreamChunk:
    delta: str
    usage: LLMUsage | None = None


class BaseLLMProvider(ABC):
    """Abstract chat-completion provider."""

    provider_name: str
    default_model: str

    @abstractmethod
    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """Return a complete chat completion."""

    @abstractmethod
    async def stream(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[LLMStreamChunk]:
        """Stream a chat completion as text deltas."""

    @abstractmethod
    async def health(self) -> tuple[bool, str]:
        """Report provider availability without making paid API calls."""

    async def close(self) -> None:
        """Release provider resources."""
        return None


def estimate_tokens(text: str) -> int:
    """Rough token estimate used by offline providers."""
    if not text:
        return 0
    return max(1, len(text) // 4)

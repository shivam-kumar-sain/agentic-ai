"""LLM provider factory."""

from __future__ import annotations

from src.core.config import Settings
from src.llm.base import BaseLLMProvider
from src.llm.mock_provider import MockLLMProvider
from src.llm.openai_provider import OpenAICompatibleProvider


def create_llm_provider(settings: Settings) -> BaseLLMProvider:
    if settings.llm_provider == "openai":
        return OpenAICompatibleProvider(settings)
    return MockLLMProvider()

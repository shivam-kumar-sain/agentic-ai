"""Unit tests for pure components and settings validation."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from pydantic import ValidationError
from src.chunking.text_chunker import TextChunker
from src.core.config import Settings
from src.core.exceptions import AppValidationError, TokenError
from src.core.rate_limit import RateLimiter
from src.core.security import SecurityManager
from src.embeddings.hash_embeddings import HashEmbeddingProvider
from src.tools.base import ToolContext
from src.tools.calculator import CalculatorTool
from src.vectordb.base import VectorRecord
from src.vectordb.memory_store import MemoryVectorStore


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "jwt_secret_key": "unit-test-secret-" + "y" * 40,
        "app_env": "test",
        "bcrypt_rounds": 4,
        "redis_enabled": False,
        "db_schema": "",
    }
    values.update(overrides)
    return Settings(**values)


def test_settings_reject_insecure_production_configuration() -> None:
    with pytest.raises(ValidationError):
        make_settings(app_env="production", jwt_secret_key="change-me-" + "z" * 40)

    with pytest.raises(ValidationError):
        make_settings(llm_provider="openai", llm_api_key=None)

    with pytest.raises(ValidationError):
        make_settings(rag_chunk_size=100, rag_chunk_overlap=100)

    with pytest.raises(ValidationError):
        make_settings(jwt_secret_key="too-short")


def test_settings_derived_properties() -> None:
    settings = make_settings(
        cors_origins="http://a.test, http://b.test",
        allowed_upload_extensions=".pdf, .TXT",
        db_schema='"development"',
    )

    assert settings.cors_origins_list == ["http://a.test", "http://b.test"]
    assert settings.allowed_upload_extensions_list == [".pdf", ".txt"]
    assert settings.schema == "development"
    assert settings.async_database_url.startswith("postgresql+asyncpg://")


def test_password_hashing_and_jwt_roundtrip() -> None:
    settings = make_settings()
    security = SecurityManager(settings)
    hashed = security.hash_password("CorrectHorseBatteryStaple")

    assert hashed != "CorrectHorseBatteryStaple"
    assert security.verify_password("CorrectHorseBatteryStaple", hashed)
    assert not security.verify_password("wrong", hashed)

    user_id = uuid.uuid4()
    access = security.create_access_token(user_id=user_id, role="user", token_version=2)
    payload = security.decode_token(access.token, expected_type="access")
    assert payload["sub"] == str(user_id)
    assert payload["role"] == "user"
    assert payload["ver"] == 2

    with pytest.raises(TokenError):
        security.decode_token(access.token, expected_type="refresh")
    with pytest.raises(TokenError):
        security.decode_token("not-a-token")


def test_text_chunker_respects_limits_and_overlap() -> None:
    chunker = TextChunker(chunk_size=60, chunk_overlap=12, min_chunk_size=10)
    text = " ".join(
        f"Sentence number {index} contains useful information." for index in range(40)
    )

    chunks = chunker.split(text)

    assert chunks
    assert all(0 < len(chunk) <= 60 for chunk in chunks)
    assert "Sentence number 0" in chunks[0]
    assert chunker.split("   \n\n ") == []
    assert chunker.split("Short text.") == ["Short text."]


def test_hash_embeddings_are_deterministic() -> None:
    provider = HashEmbeddingProvider(dimension=64)

    first = provider._embed("Agentic AI retrieval")
    second = provider._embed("Agentic AI retrieval")
    different = provider._embed("Completely unrelated content")

    assert first == second
    assert first != different
    assert len(first) == 64
    assert len(provider._embed("")) == 64


async def test_calculator_is_safe_and_correct() -> None:
    calculator = CalculatorTool()
    context = ToolContext(user_id=uuid.uuid4())

    assert await calculator.execute({"expression": "(2 + 3) * 4"}, context) == "20"
    assert await calculator.execute({"expression": "10 / 4"}, context) == "2.5"
    assert await calculator.execute({"expression": "-7 % 3"}, context) == "2"

    with pytest.raises(AppValidationError):
        await calculator.execute({"expression": "2 ** 101"}, context)
    with pytest.raises(AppValidationError):
        await calculator.execute({"expression": "1 / 0"}, context)
    with pytest.raises(AppValidationError):
        await calculator.execute({"expression": "__import__('os')"}, context)


async def test_memory_vector_store_filters_and_deletes() -> None:
    store = MemoryVectorStore(dimension=3)
    await store.upsert(
        [
            VectorRecord(
                id="a",
                text="alpha",
                embedding=[1.0, 0.0, 0.0],
                metadata={"user_id": "u1", "document_id": "d1"},
            ),
            VectorRecord(
                id="b",
                text="beta",
                embedding=[0.0, 1.0, 0.0],
                metadata={"user_id": "u2", "document_id": "d2"},
            ),
        ]
    )

    results = await store.query([1.0, 0.0, 0.0], top_k=5, where={"user_id": "u1"})
    assert [result.id for result in results] == ["a"]
    assert results[0].score == pytest.approx(1.0)

    await store.delete({"user_id": "u1"})
    assert await store.count() == 1
    assert (await store.health())[0] is True

    with pytest.raises(ValueError):
        await store.upsert(
            [VectorRecord(id="c", text="bad", embedding=[1.0], metadata={})]
        )


async def test_cache_and_rate_limiter(app: Any) -> None:
    cache = app.state.container.cache

    await cache.set_json("unit:key", {"value": 1}, ttl=30)
    assert await cache.get_json("unit:key") == {"value": 1}
    await cache.delete("unit:key")
    assert await cache.get_json("unit:key") is None

    settings = app.state.container.settings.model_copy(
        update={"rate_limit_requests": 2, "rate_limit_window_seconds": 60}
    )
    limiter = RateLimiter(cache, settings)

    assert (await limiter.check("client")).allowed is True
    assert (await limiter.check("client")).allowed is True
    blocked = await limiter.check("client")
    assert blocked.allowed is False
    assert blocked.remaining == 0

"""Shared pytest fixtures for API and unit tests."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest_asyncio
from main import create_app
from src.core.config import Settings

from tests.helpers import register_user

TEST_JWT_SECRET = "test-secret-key-" + "x" * 48


def build_settings(path: Path, **overrides: Any) -> Settings:
    """Create isolated settings backed by an in-memory SQLite database."""
    values: dict[str, Any] = {
        "jwt_secret_key": TEST_JWT_SECRET,
        "app_env": "test",
        "db_schema": "",
        "database_url_override": "sqlite+aiosqlite:///:memory:",
        "auto_create_tables": True,
        "redis_enabled": False,
        "rate_limit_enabled": False,
        "llm_provider": "mock",
        "embedding_provider": "hash",
        "vector_store_provider": "memory",
        "document_processing_background": False,
        "trusted_hosts": "testserver,localhost,test",
        "cors_origins": "http://testserver",
        "log_level": "WARNING",
        "log_json": False,
        "bcrypt_rounds": 4,
        "data_dir": str(path / "data"),
        "upload_dir": str(path / "uploads"),
        "log_dir": str(path / "logs"),
        "chroma_path": str(path / "chroma"),
    }
    values.update(overrides)
    return Settings(**values)


@pytest_asyncio.fixture
async def app_factory(tmp_path_factory: Any) -> AsyncIterator[Callable[..., Any]]:
    """Return an async context manager that builds isolated app instances."""

    @asynccontextmanager
    async def factory(**overrides: Any):
        path = tmp_path_factory.mktemp("app")
        settings = build_settings(path, **overrides)
        application = create_app(settings)
        async with application.router.lifespan_context(application):
            yield application

    yield factory


@pytest_asyncio.fixture
async def app(app_factory: Callable[..., Any]):
    async with app_factory() as application:
        yield application


@pytest_asyncio.fixture
async def client(app: Any) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
        headers={"user-agent": "pytest"},
    ) as async_client:
        yield async_client


@pytest_asyncio.fixture
async def auth_user(client: httpx.AsyncClient) -> dict[str, Any]:
    return await register_user(client)


@pytest_asyncio.fixture
async def second_user(client: httpx.AsyncClient) -> dict[str, Any]:
    return await register_user(client, full_name="Second User")

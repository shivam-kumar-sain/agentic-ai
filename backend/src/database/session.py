"""Async database engine, session factory and lifecycle helpers."""

from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from src.core.config import Settings
from src.core.logging import get_logger

logger = get_logger(__name__)

_SAFE_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class Database:
    """Owns the SQLAlchemy engine and session factory."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self.engine: AsyncEngine = self._build_engine()
        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

    def _build_engine(self) -> AsyncEngine:
        settings = self._settings
        url = settings.async_database_url
        kwargs: dict = {
            "echo": settings.db_echo,
            "pool_pre_ping": True,
        }
        if url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
            if ":memory:" in url:
                from sqlalchemy.pool import StaticPool

                kwargs["poolclass"] = StaticPool
        else:
            kwargs.update(
                pool_size=settings.db_pool_size,
                max_overflow=settings.db_max_overflow,
                pool_timeout=settings.db_pool_timeout,
                pool_recycle=1800,
            )
            if "postgresql+asyncpg" in url:
                server_settings = {"application_name": settings.app_name}
                if settings.schema:
                    server_settings["search_path"] = settings.schema
                kwargs["connect_args"] = {"server_settings": server_settings}
        return create_async_engine(url, **kwargs)

    async def ping(self) -> bool:
        try:
            async with self.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
            return True
        except Exception as exc:  # pragma: no cover - depends on environment
            logger.error("Database ping failed: %s", exc)
            return False

    async def initialize(self) -> None:
        """Create the schema (PostgreSQL) and optional tables for development."""
        settings = self._settings
        is_postgres = settings.async_database_url.startswith("postgresql")
        if settings.schema and is_postgres:
            schema = settings.schema
            if not _SAFE_IDENTIFIER.match(schema):
                raise ValueError(f"Invalid database schema name: {schema!r}")
            async with self.engine.begin() as connection:
                await connection.execute(
                    text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
                )

        if settings.auto_create_tables:
            import src.models  # noqa: F401  (register all models on the metadata)
            from src.database.base import Base

            async with self.engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            logger.info("Database tables ensured")

        if not await self.ping():
            raise RuntimeError("Unable to connect to the database")

    async def dispose(self) -> None:
        await self.engine.dispose()
        logger.info("Database engine disposed")

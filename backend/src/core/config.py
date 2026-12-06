"""Centralized application configuration.

All settings are loaded from environment variables and/or the ``.env`` file
located in the backend root directory.  Validation is performed at startup so
that misconfiguration fails fast instead of surfacing at request time.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote_plus

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]

Environment = Literal["development", "test", "production"]
LLMProviderName = Literal["mock", "openai"]
EmbeddingProviderName = Literal["hash", "sentence_transformers"]
VectorStoreProviderName = Literal["memory", "chroma"]


class Settings(BaseSettings):
    """Strongly typed application settings."""

    # ------------------------------------------------------------------
    # Application
    # ------------------------------------------------------------------
    app_name: str = "Vidhya AI Assistant"
    app_version: str = "1.0.0"
    app_description: str = "Private agentic AI assistant API"
    app_title: str = "Vidhya API Documentation"
    app_env: Environment = "development"
    debug: bool = False

    api_v1_prefix: str = "/api/v1"
    docs_url: str | None = "/docs"
    redoc_url: str | None = "/redoc"
    openapi_url: str | None = "/openapi.json"
    base_url: str | None = "http://127.0.0.1:8000"

    # ------------------------------------------------------------------
    # Server
    # ------------------------------------------------------------------
    server_host: str = "127.0.0.1"
    server_port: int = 8000
    server_reload: bool = True

    # ------------------------------------------------------------------
    # Paths & uploads
    # ------------------------------------------------------------------
    data_dir: str = "data"
    upload_dir: str = "data/uploads"
    log_dir: str = "logs"
    max_upload_size_mb: int = 20
    allowed_upload_extensions: str = ".pdf,.txt,.md,.html"

    # ------------------------------------------------------------------
    # Database
    # ------------------------------------------------------------------
    db_user: str = "postgres"
    db_password: str = "postgres"
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "vidhya_db"
    db_schema: str = ""
    db_echo: bool = False
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: int = 30
    database_url_override: str | None = None
    auto_create_tables: bool = True

    # ------------------------------------------------------------------
    # Redis / cache
    # ------------------------------------------------------------------
    redis_url: str = "redis://localhost:6379/0"
    redis_enabled: bool = True
    cache_ttl_seconds: int = 300

    # ------------------------------------------------------------------
    # Security / JWT
    # ------------------------------------------------------------------
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "vidhya-ai"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    password_min_length: int = 8
    bcrypt_rounds: int = 12

    # Optional bootstrap administrator (created on startup when both are set)
    admin_email: str | None = None
    admin_password: str | None = None

    # ------------------------------------------------------------------
    # HTTP protections
    # ------------------------------------------------------------------
    cors_origins: str = "http://localhost:3000,http://localhost:8501"
    trusted_hosts: str = "localhost,127.0.0.1,testserver"
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 120
    rate_limit_window_seconds: int = 60
    request_timeout_seconds: float = 60.0
    max_request_size_bytes: int = 30 * 1024 * 1024

    # ------------------------------------------------------------------
    # LLM
    # ------------------------------------------------------------------
    llm_provider: LLMProviderName = "mock"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.2
    llm_max_tokens: int = 1024
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 2
    max_history_messages: int = 20
    # Provider-specific fields merged into every chat request body.
    # Example for DeepSeek: {"thinking": {"type": "disabled"}}
    llm_extra_body: dict[str, Any] = Field(default_factory=dict)

    # ------------------------------------------------------------------
    # Embeddings / vector store / RAG
    # ------------------------------------------------------------------
    embedding_provider: EmbeddingProviderName = "hash"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimension: int = 384
    vector_store_provider: VectorStoreProviderName = "chroma"
    chroma_path: str = "data/chroma"
    rag_top_k: int = 5
    rag_chunk_size: int = 1000
    rag_chunk_overlap: int = 150
    rag_min_chunk_size: int = 50

    # ------------------------------------------------------------------
    # Agents
    # ------------------------------------------------------------------
    agent_max_steps: int = 4
    default_agent_name: str = "General Assistant"

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------
    log_level: str = "INFO"
    log_json: bool | None = None
    log_file: str = "app.log"

    # ------------------------------------------------------------------
    # Background processing
    # ------------------------------------------------------------------
    document_processing_background: bool = True

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------------
    # Validators
    # ------------------------------------------------------------------
    @model_validator(mode="after")
    def _validate_security(self) -> Settings:
        if self.app_env == "production" and "change-me" in self.jwt_secret_key.lower():
            raise ValueError("JWT_SECRET_KEY must be changed before running in production")
        if self.llm_provider == "openai" and not self.llm_api_key:
            raise ValueError("LLM_API_KEY is required when LLM_PROVIDER=openai")
        if self.rag_chunk_overlap >= self.rag_chunk_size:
            raise ValueError("RAG_CHUNK_OVERLAP must be smaller than RAG_CHUNK_SIZE")
        return self

    # ------------------------------------------------------------------
    # Derived properties
    # ------------------------------------------------------------------
    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_test(self) -> bool:
        return self.app_env == "test"

    @property
    def schema(self) -> str | None:
        schema = (self.db_schema or "").strip().strip("\"'")
        return schema or None

    @property
    def database_url(self) -> str:
        """Synchronous SQLAlchemy URL (used by Alembic)."""
        if self.database_url_override:
            return self.database_url_override.replace("+asyncpg", "").replace("+aiosqlite", "")
        password = quote_plus(self.db_password)
        return (
            f"postgresql://{self.db_user}:{password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def async_database_url(self) -> str:
        """Asynchronous SQLAlchemy URL (used by the application)."""
        if self.database_url_override:
            return self.database_url_override
        password = quote_plus(self.db_password)
        return (
            f"postgresql+asyncpg://{self.db_user}:{password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def trusted_hosts_list(self) -> list[str]:
        return [host.strip() for host in self.trusted_hosts.split(",") if host.strip()]

    @property
    def allowed_upload_extensions_list(self) -> list[str]:
        return [
            ext.strip().lower()
            for ext in self.allowed_upload_extensions.split(",")
            if ext.strip()
        ]

    def _resolve(self, value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else (BASE_DIR / path)

    @property
    def data_path(self) -> Path:
        return self._resolve(self.data_dir)

    @property
    def upload_path(self) -> Path:
        return self._resolve(self.upload_dir)

    @property
    def log_path(self) -> Path:
        return self._resolve(self.log_dir)

    @property
    def chroma_path_resolved(self) -> Path:
        return self._resolve(self.chroma_path)

    @property
    def json_logs(self) -> bool:
        return self.log_json if self.log_json is not None else self.is_production


@lru_cache
def get_settings() -> Settings:
    """Return a cached application settings instance."""
    return Settings()


settings = get_settings()

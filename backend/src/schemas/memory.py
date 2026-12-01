"""Memory, usage and health schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class MemoryCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    key: str | None = Field(default=None, max_length=120)
    importance: int = Field(default=3, ge=1, le=5)


class MemoryUpdate(BaseModel):
    content: str | None = Field(default=None, min_length=1, max_length=4000)
    key: str | None = Field(default=None, max_length=120)
    importance: int | None = Field(default=None, ge=1, le=5)


class MemoryPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key: str | None
    content: str
    importance: int
    created_at: datetime
    updated_at: datetime


class UsageSummary(BaseModel):
    requests: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    avg_latency_ms: float = 0.0
    by_model: list[dict[str, Any]] = Field(default_factory=list)


class ComponentHealth(BaseModel):
    name: str
    status: str
    detail: str | None = None


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str
    components: list[ComponentHealth] = Field(default_factory=list)
